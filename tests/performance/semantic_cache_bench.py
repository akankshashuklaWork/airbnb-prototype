"""Semantic cache benchmark on the real local models (Ollama): hit rate, latency and model calls avoided.

    .venv/bin/python tests/performance/semantic_cache_bench.py --out ~/perf-results/semantic-cache [--mongo]

Four phases against an empty cache: `cold` (first sight of 8 requests), `repeated` (the same 8 again), `reworded` (16
rewordings that keep the facts the rules read) and `changed_facts` (the same wording with another city, which must never
hit). Needs Ollama with the parser model and nomic-embed-text. --mongo keeps entries in a scratch Mongo database instead
of memory. Env: OLLAMA_URL, OLLAMA_MODEL, MONGO_URL.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "services" / "ai-service"))
for lib in ("event-contracts", "platform", "api-contract"):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared" / lib / "src"))

from app.agents.requirements import OllamaParser  # noqa: E402
from app.agents.semantic_cache import (  # noqa: E402
    CachedParser,
    MemoryCacheStore,
    MongoCacheStore,
    OllamaEmbedder,
    cosine,
    fingerprint,
)

BASE = [
    "Cheap apartment in San Jose for 2 guests from 2026-12-11 to 2026-12-14 under $150 a night with wifi",
    "Quiet cabin in Seattle for 4 guests from 2026-12-20 to 2026-12-23 with parking",
    "Beach house in Miami for 6 guests from 2026-12-26 to 2026-12-30 with pool, min rating 4.5",
    "Modern loft in Austin for 2 guests from 2026-12-12 to 2026-12-15 with workspace and wifi",
    "Family house in Denver for 5 guests from 2026-12-18 to 2026-12-22 with parking and kitchen",
    "Cozy room in Portland for 1 guest from 2026-12-10 to 2026-12-12 under $90 a night",
    "Villa in San Francisco for 8 guests from 2026-12-27 to 2026-12-31 with hot tub and parking",
    "Condo in Boston for 3 guests from 2026-12-15 to 2026-12-18 with gym, min rating 4",
]
REWORDED = [
    "An affordable apartment in San Jose for 2 guests from 2026-12-11 to 2026-12-14 under $150 a night with wifi",
    "Budget apartment in San Jose, 2 guests, from 2026-12-11 to 2026-12-14, under $150 a night, wifi",
    "A peaceful cabin in Seattle for 4 guests from 2026-12-20 to 2026-12-23 with parking",
    "Seattle cabin, quiet, for 4 guests from 2026-12-20 to 2026-12-23 with parking",
    "Beachfront house in Miami for 6 guests from 2026-12-26 to 2026-12-30 with pool, min rating 4.5",
    "House near the beach in Miami for 6 guests from 2026-12-26 to 2026-12-30 with pool, min rating 4.5",
    "Stylish loft in Austin for 2 guests from 2026-12-12 to 2026-12-15 with workspace and wifi",
    "Contemporary loft in Austin for 2 guests from 2026-12-12 to 2026-12-15 with wifi and workspace",
    "Spacious family house in Denver for 5 guests from 2026-12-18 to 2026-12-22 with kitchen and parking",
    "Large house in Denver for 5 guests from 2026-12-18 to 2026-12-22 with parking and kitchen",
    "Comfortable room in Portland for 1 guest from 2026-12-10 to 2026-12-12 under $90 a night",
    "Simple room in Portland for 1 guest from 2026-12-10 to 2026-12-12 under $90 a night",
    "Large villa in San Francisco for 8 guests from 2026-12-27 to 2026-12-31 with parking and hot tub",
    "Luxury villa in San Francisco for 8 guests from 2026-12-27 to 2026-12-31 with hot tub and parking",
    "Modern condo in Boston for 3 guests from 2026-12-15 to 2026-12-18 with gym, min rating 4",
    "Nice condo in Boston for 3 guests from 2026-12-15 to 2026-12-18 with gym, min rating 4",
]
CHANGED = [t.replace("San Jose", "Chicago").replace("Seattle", "Phoenix").replace("Miami", "Tampa").replace("Austin", "Dallas")
            .replace("Denver", "Reno").replace("Portland", "Eugene").replace("San Francisco", "Oakland").replace("Boston", "Salem")
           for t in BASE]


def run_phase(parser: CachedParser, name: str, texts: list[str], rows: list[dict]) -> None:
    for text in texts:
        started = time.perf_counter()
        parser.parse(text)
        rows.append({"phase": name, "result": parser.stats.last, "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                     "text": text})


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--mongo", action="store_true")
    ap.add_argument("--timeout", type=float, default=180)
    a = ap.parse_args()
    out = Path(a.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
    model = os.getenv("OLLAMA_MODEL", "qwen3:8b")
    embedder = OllamaEmbedder(url, timeout=30)
    client = None
    if a.mongo:
        from pymongo import MongoClient
        client = MongoClient(os.getenv("MONGO_URL", "mongodb://127.0.0.1:27017"), serverSelectionTimeoutMS=3000, tz_aware=True)
        db = client["semantic_cache_bench"]
        db.drop_collection("semantic_cache")
        store = MongoCacheStore(db)
        store.ensure_indexes()
    else:
        store = MemoryCacheStore()
    parser = CachedParser(OllamaParser(url, model, timeout=a.timeout), embedder, store)
    rows: list[dict] = []
    for name, texts in (("cold", BASE), ("repeated", BASE), ("reworded", REWORDED), ("changed_facts", CHANGED)):
        run_phase(parser, name, texts, rows)

    vectors = {t: embedder.embed(t) for t in BASE + REWORDED + CHANGED}
    pairs = []
    for i, text in enumerate(REWORDED):
        base = BASE[i // 2]
        pairs.append({"kind": "reworded", "similarity": round(cosine(vectors[text], vectors[base]), 3),
                      "same_facts": fingerprint(text) == fingerprint(base)})
    for text, base in zip(CHANGED, BASE, strict=True):
        pairs.append({"kind": "changed_facts", "similarity": round(cosine(vectors[text], vectors[base]), 3),
                      "same_facts": fingerprint(text) == fingerprint(base)})
    with (out / "requests.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["phase", "result", "latency_ms", "text"])
        w.writeheader()
        w.writerows(rows)

    summary = {"model": model, "embed_model": embedder.model, "threshold": parser.threshold,
               "store": "mongo" if a.mongo else "memory", "phases": {}}
    for phase in ("cold", "repeated", "reworded", "changed_facts"):
        part = [r for r in rows if r["phase"] == phase]
        hits = [r for r in part if r["result"] == "hit"]
        misses = [r for r in part if r["result"] == "miss"]
        summary["phases"][phase] = {
            "requests": len(part), "hits": len(hits), "hit_rate": round(len(hits) / len(part), 3),
            "mean_ms_hit": round(statistics.mean(r["latency_ms"] for r in hits), 1) if hits else None,
            "mean_ms_miss": round(statistics.mean(r["latency_ms"] for r in misses), 1) if misses else None}
    summary["model_calls_without_cache"] = len(rows)
    summary["model_calls_with_cache"] = parser.stats.misses
    summary["model_calls_avoided"] = parser.stats.hits
    summary["model_seconds_saved"] = round(parser.stats.model_ms_saved / 1000, 1)
    summary["cache_errors"] = parser.stats.errors
    summary["similarity_pairs"] = pairs
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    if client is not None:
        client["semantic_cache_bench"].drop_collection("semantic_cache")
        client.close()
    print(json.dumps({k: v for k, v in summary.items() if k != "similarity_pairs"}, indent=2))


if __name__ == "__main__":
    main()
