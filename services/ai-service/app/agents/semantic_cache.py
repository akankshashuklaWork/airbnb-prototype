"""Semantic cache in front of the parser's language-model call (US-38 follow-up, slide 6).

A request worded differently ("cheap place in San Jose for 2" and "affordable stay in San Jose for two") means the same
thing, so the model need not run twice. The model's answer is reused only when BOTH hold:

1. the new text's embedding is at least `threshold` similar to a stored text's embedding, and
2. the facts the deterministic rules read from the text (city, dates, guests, budget, rating, amenities, types) are
   identical. Wording may differ; a different city or date can never hit.

Anything else is a miss and the model runs as before. A failing embedder or store never fails a request: the model runs.
The cached value is the model's raw `Requirements`; `parse_request` still checks it against the NEW text afterwards.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

import httpx

from .requirements import OllamaParser, Requirements, parse_rules

DEFAULT_THRESHOLD = 0.85  # measured: paraphrases ~0.87, different requests ~0.45 (nomic-embed-text)
MAX_CANDIDATES = 50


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
    model_ms_saved: float = 0.0
    last: str = ""
    _per_miss_ms: list[float] = field(default_factory=list)

    @property
    def hit_ratio(self) -> float | None:
        total = self.hits + self.misses
        return self.hits / total if total else None


class CachedParser:
    """Drop-in for `OllamaParser`: same `.model` and `.parse(text)`; adds the semantic cache."""

    def __init__(self, llm: OllamaParser, embedder: OllamaEmbedder, store: CacheStore, *,
                 threshold: float = DEFAULT_THRESHOLD, clock=lambda: datetime.now(UTC)):
        self.llm, self.embedder, self.store = llm, embedder, store
        self.threshold, self.clock = threshold, clock
        self.stats = CacheStats()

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
