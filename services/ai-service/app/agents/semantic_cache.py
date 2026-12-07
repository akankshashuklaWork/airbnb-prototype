"""Semantic cache in front of the parser's language-model call (US-38 follow-up, slide 6).

A request worded differently ("cheap place in San Jose for 2" and "affordable stay in San Jose for two") means the same
thing, so the model need not run twice. The model's answer is reused only when BOTH hold:

1. the new text's embedding is at least `threshold` similar to a stored text's embedding, and
2. the facts the deterministic rules read from the text (city, dates, guests, budget, rating, amenities, types) are
   identical. Wording may differ; a different city or date can never hit.

Anything else is a miss and the model runs as before. A failing embedder or store never fails a request: the model runs.
The cached value is the model's raw `Requirements`; `parse_request` still checks it against the NEW text afterwards.

Miss mode (`SEMANTIC_MISS`). `wait` (default) runs the model on a miss and the request waits for it. `rules` answers a miss
at once with the deterministic rules (`ParserUnavailable`, the same fallback as a model timeout) and hands the text to
one background thread that runs the model and stores the answer, so the next request with that meaning is a hit. Why:
a parser consumer handles one Kafka message at a time and a partition keeps order, so with `wait` one slow model call on
a CPU (30 to 150 s measured) holds every cache hit queued behind it (docs/evidence/perf/diagnosis-20261130/). The cost:
the first request with a new meaning gets the rules' reading instead of the model's.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import queue
import threading
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

import httpx

from .requirements import OllamaParser, ParserUnavailable, Requirements, parse_rules

DEFAULT_THRESHOLD = 0.85
MAX_CANDIDATES = 50
MISS_MODES = ("wait", "rules")
FILL_QUEUE = 32  # misses waiting for the background model; more are dropped (the next miss of that text queues it again)

log = logging.getLogger(__name__)


class EmbeddingUnavailable(Exception):
    pass


class OllamaEmbedder:
    def __init__(self, base_url: str, model: str = "nomic-embed-text", *, timeout: float = 5.0,
                 client: httpx.Client | None = None):
        self.client = client or httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)
        self.model = model

    def embed(self, text: str) -> list[float]:
        try:
            response = self.client.post("/api/embed", json={"model": self.model, "input": text})
            response.raise_for_status()
            vector = response.json()["embeddings"][0]
            return [float(x) for x in vector]
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise EmbeddingUnavailable(f"embedding failed: {type(exc).__name__}") from exc


class CacheStore(Protocol):
    def candidates(self, fingerprint: str, model: str) -> list[dict[str, Any]]: ...
    def save(self, entry: dict[str, Any]) -> None: ...


class MemoryCacheStore:
    def __init__(self):
        self.entries: list[dict[str, Any]] = []

    def candidates(self, fingerprint: str, model: str) -> list[dict[str, Any]]:
        found = [e for e in self.entries if e["fingerprint"] == fingerprint and e["model"] == model]
        return found[-MAX_CANDIDATES:]

    def save(self, entry: dict[str, Any]) -> None:
        self.entries.append(entry)


class MongoCacheStore:
    """Collection `semantic_cache`; entries expire after 7 days."""

    def __init__(self, database):
        self.col = database["semantic_cache"]

    def ensure_indexes(self) -> None:
        self.col.create_index([("fingerprint", 1), ("model", 1), ("created_at", -1)])
        self.col.create_index("created_at", expireAfterSeconds=7 * 24 * 3600)

    def candidates(self, fingerprint: str, model: str) -> list[dict[str, Any]]:
        cursor = self.col.find({"fingerprint": fingerprint, "model": model}, {"_id": 0})
        return list(cursor.sort("created_at", -1).limit(MAX_CANDIDATES))

    def save(self, entry: dict[str, Any]) -> None:
        self.col.insert_one(dict(entry))


def cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def fingerprint(text: str) -> str:
    """The facts the rules read from the text. A cached model answer is reused only for the same facts."""
    r = parse_rules(text).requirements
    facts = {
        "city": (r.city or "").casefold(), "check_in": str(r.check_in), "check_out": str(r.check_out),
        "guests": r.guests, "max_price": r.max_price_per_night, "min_rating": r.min_rating,
        "amenities": sorted(a.casefold() for a in r.required_amenities),
        "types": sorted(t.casefold() for t in r.property_types),
        "prefs": sorted(p.casefold() for p in r.soft_preferences),
    }
    return hashlib.sha256(json.dumps(facts, sort_keys=True).encode()).hexdigest()


@dataclass
class CacheStats:
    hits: int = 0
    misses: int = 0
    errors: int = 0  # embedder or store failed: the model ran anyway
    filled: int = 0  # misses the background model answered and stored (miss mode `rules`)
    fill_dropped: int = 0  # misses not queued: the queue was full
    fill_failed: int = 0  # the background model or the store failed; nothing stored
    model_ms_saved: float = 0.0
    last: str = ""
    _per_miss_ms: list[float] = field(default_factory=list)

    @property
    def hit_ratio(self) -> float | None:
        total = self.hits + self.misses
        return self.hits / total if total else None


class BackgroundFill:
    """One daemon thread that runs the model for cache misses and stores the answers. At most one job per text at a time."""

    def __init__(self, llm: OllamaParser, store: CacheStore, stats: CacheStats, clock, *, size: int = FILL_QUEUE):
        self.llm, self.store, self.stats, self.clock = llm, store, stats, clock
        self.jobs: queue.Queue = queue.Queue(maxsize=size)
        self.pending: set[str] = set()
        self.lock = threading.Lock()
        threading.Thread(target=self._work, name="semantic-cache-fill", daemon=True).start()

    def submit(self, text: str, key: str, vector: list[float]) -> None:
        name = " ".join(text.casefold().split())
        with self.lock:
            if name in self.pending:
                return
            try:
                self.jobs.put_nowait((name, text, key, vector))
            except queue.Full:
                self.stats.fill_dropped += 1
                return
            self.pending.add(name)

    def join(self) -> None:
        """Wait until every queued miss is answered (tests and shutdown)."""
        self.jobs.join()

    def _work(self) -> None:
        while True:
            name, text, key, vector = self.jobs.get()
            try:
                started = time.perf_counter()
                result = self.llm.parse(text)
                self.store.save({
                    "fingerprint": key, "model": self.llm.model, "text": text, "embedding": vector,
                    "requirements": result.model_dump(mode="json"),
                    "model_ms": (time.perf_counter() - started) * 1000, "created_at": self.clock(),
                })
                self.stats.filled += 1
            except Exception as exc:  # noqa: BLE001 - a background failure must not stop the thread
                self.stats.fill_failed += 1
                log.warning("semantic cache fill failed: %s", type(exc).__name__)
            finally:
                with self.lock:
                    self.pending.discard(name)
                self.jobs.task_done()


class CachedParser:
    """Drop-in for `OllamaParser`: same `.model` and `.parse(text)`; adds the semantic cache."""

    def __init__(self, llm: OllamaParser, embedder: OllamaEmbedder, store: CacheStore, *,
                 threshold: float = DEFAULT_THRESHOLD, miss_mode: str = "wait", clock=lambda: datetime.now(UTC)):
        if miss_mode not in MISS_MODES:
            raise ValueError(f"miss_mode must be one of {MISS_MODES}, not {miss_mode!r}")
        self.llm, self.embedder, self.store = llm, embedder, store
        self.threshold, self.clock, self.miss_mode = threshold, clock, miss_mode
        self.stats = CacheStats()
        self.fill = BackgroundFill(llm, store, self.stats, clock) if miss_mode == "rules" else None

    @property
    def model(self) -> str:
        return self.llm.model

    def parse(self, text: str) -> Requirements:
        vector = key = None
        try:
            key = fingerprint(text)
            vector = self.embedder.embed(text)
            best, best_score = None, 0.0
            for entry in self.store.candidates(key, self.llm.model):
                score = cosine(vector, entry["embedding"])
                if score > best_score:
                    best, best_score = entry, score
            if best is not None and best_score >= self.threshold:
                self.stats.hits += 1
                self.stats.last = "hit"
                self.stats.model_ms_saved += float(best.get("model_ms", 0.0))
                return Requirements.model_validate(best["requirements"])
        except Exception:  # noqa: BLE001 - a cache fault must never fail a request; run the model
            self.stats.errors += 1
            vector = None
        if self.fill is not None:  # miss mode `rules`: never hold the consumer for the model
            self.stats.misses += 1
            self.stats.last = "miss"
            if vector is not None and key is not None:
                self.fill.submit(text, key, vector)
            raise ParserUnavailable("semantic cache miss: rules now, the model fills the cache in the background")
        started = time.perf_counter()
        result = self.llm.parse(text)  # may raise ParserUnavailable: unchanged behaviour
        model_ms = (time.perf_counter() - started) * 1000
        self.stats.misses += 1
        self.stats.last = "miss"
        if vector is not None and key is not None:
            try:
                self.store.save({
                    "fingerprint": key, "model": self.llm.model, "text": text, "embedding": vector,
                    "requirements": result.model_dump(mode="json"), "model_ms": model_ms,
                    "created_at": self.clock(),
                })
            except Exception:  # noqa: BLE001
                self.stats.errors += 1
        return result
