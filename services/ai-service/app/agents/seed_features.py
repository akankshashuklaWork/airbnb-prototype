"""Seed `property_features` for the properties of one parsed request, so the risk agent has data to read (US-27).

Nothing in the system computes host and review signals from real booking history yet. This script fills the gap for the
demo and the tests with SYNTHETIC values: they are derived from a hash of the property id, so the same property always
gets the same numbers, and every document says `"source": "synthetic-seed"`. It never overwrites a document whose source
is something else.

    PYTHONPATH=services/ai-service:shared/event-contracts/src:shared/platform/src \\
        .venv/bin/python -m app.agents.seed_features POOL_ID [--dry-run]

Env: MONGO_URL, MONGO_DB (the same as the other agents).
"""
from __future__ import annotations

import argparse
import hashlib
from datetime import UTC, datetime
from typing import Any

SOURCE = "synthetic-seed"


def _unit(property_id: str, name: str) -> float:
    """A number in [0, 1) that depends only on the property id and the field name."""
    digest = hashlib.sha256(f"{property_id}:{name}".encode()).digest()
    return int.from_bytes(digest[:8], "big") / 2**64


def make_features(property_id: str, host_id: str) -> dict[str, Any]:
    """One feature document in the shape the risk agent reads (`docs/database-design.md`, `property_features`).

    Roughly one property in five trips each signal, and some have too little history to judge, so every status is exercised.
    """
    stays = int(_unit(property_id, "stays") * 41)                      # 0 to 40; under 5 means INSUFFICIENT_DATA
    reviews = int(_unit(property_id, "reviews") * 41)
    cancel = 0.0 if stays == 0 else round(_unit(property_id, "cancel") ** 3 * 0.3, 4)       # mostly low, sometimes above 10%
    complaints = 0.0 if reviews == 0 else round(_unit(property_id, "complaints") ** 3 * 0.3, 4)
    rate = round(100 - _unit(property_id, "rate") ** 3 * 40, 2)         # mostly high, sometimes under 80
    minutes = int(30 + _unit(property_id, "minutes") ** 3 * 2000)       # mostly under a day, sometimes over 1440
    return {
        "property_id": property_id,
        "host_id": host_id,
        "host_cancel_rate": cancel,
        "host_stay_count": stays,
        "cleanliness_complaint_rate": complaints,
        "cleanliness_review_count": reviews,
        "response_rate": rate,
        "response_time": minutes,
        "source": SOURCE,
    }


def seed_from_pool(database, pool_id: str, *, dry_run: bool = False) -> list[dict[str, Any]]:
    """Upsert a synthetic feature document for every property in the pool. Returns what was (or would be) written."""
    pool = database["property_pools"].find_one({"pool_id": pool_id}, {"_id": 0})
    if pool is None:
        raise SystemExit(f"pool {pool_id} was not found")
    features = database["property_features"]
    written = []
    for item in pool["properties"]:
        property_id, host_id = item.get("property_id"), item.get("host_id")
        if not isinstance(property_id, str) or not property_id:
            raise SystemExit(f"pool {pool_id} has a property without a property_id")
        if not isinstance(host_id, str) or not host_id:
            # Search results in a real pool do not carry the host (found when the debate was first run on the dev stack).
            # The risk agent only needs the stored document to name a host, so a synthetic one per property is used.
            host_id = f"host-synthetic-{property_id}"
        existing = features.find_one({"property_id": property_id}, {"source": 1})
        if existing is not None and existing.get("source") != SOURCE:
            continue  # real data: never touch it
        document = make_features(property_id, host_id)
        written.append(document)
        if not dry_run:
            features.update_one(
                {"property_id": property_id},
                {"$set": document | {"updated_datetime": datetime.now(UTC)}},
                upsert=True,
            )
    return written


def main() -> None:
    from pymongo import MongoClient

    from ..config import load_settings

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("pool_id")
    parser.add_argument("--dry-run", action="store_true", help="show what would be written, write nothing")
    args = parser.parse_args()
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        written = seed_from_pool(client[settings.mongo_db], args.pool_id, dry_run=args.dry_run)
    finally:
        client.close()
    verb = "would write" if args.dry_run else "wrote"
    print(f"{verb} {len(written)} synthetic feature document(s) for pool {args.pool_id}")


if __name__ == "__main__":
    main()
