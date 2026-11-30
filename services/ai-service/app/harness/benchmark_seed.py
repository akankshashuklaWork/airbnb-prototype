from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..agents.seed_features import SOURCE, make_features

POOL_FILE = Path(__file__).resolve().parents[4] / "evaluation" / "data" / "property_pool.json"
EXTRA_AMENITIES = ("pet_friendly",)


def host_of(property_id: str) -> str:
    return f"host-benchmark-{property_id}"


def property_row(item: dict[str, Any]) -> dict[str, Any]:
    outdoor = "with outdoor access" if item["outdoor_access"] else "without outdoor access"
    return {
        "property_id": item["property_id"],
        "host_id": host_of(item["property_id"]),
        "title": f"{item['property_type'].title()} in {item['neighborhood']}, {item['city']}",
        "description": f"Benchmark property {item['property_id']} in {item['neighborhood']}, {outdoor}.",
        "property_type": item["property_type"],
        "address_line": f"{item['neighborhood']}, {item['city']}",
        "city": item["city"],
        "state": item["state"],
        "capacity": item["max_guests"],
        "bedrooms": 1,
        "bathrooms": 1,
        "nightly_price": item["nightly_price"],
        "cleaning_fee": 0,
        "status": "ACTIVE",
        "rating": item["rating"],
        "review_count": item["review_count"],
    }


def load_pool(path: Path = POOL_FILE) -> dict[str, Any]:
    pool = json.loads(path.read_text(encoding="utf-8"))
    ids = [item["property_id"] for item in pool["properties"]]
    if len(ids) != 200 or len(set(ids)) != 200:
        raise SystemExit(f"{path} must hold 200 unique properties, found {len(set(ids))}")
    return pool


def foreign_properties(cursor, ids: list[str]) -> int:
    marks = ", ".join(["%s"] * len(ids))
    cursor.execute(f"SELECT COUNT(*) FROM properties WHERE property_id NOT IN ({marks})", ids)
    return int(cursor.fetchone()[0])


def seed_mysql(connection, pool: dict[str, Any]) -> int:
    items = pool["properties"]
    ids = [item["property_id"] for item in items]
    with connection.cursor() as cursor:
        others = foreign_properties(cursor, ids)
        if others:
            raise SystemExit(f"this database already holds {others} properties outside the benchmark pool; "
                             "seed only the benchmark MySQL (evaluation/docker-compose.benchmark.yml)")
        for amenity in EXTRA_AMENITIES:
            cursor.execute("INSERT IGNORE INTO amenities (amenity) VALUES (%s)", (amenity,))
        for item in items:
            row = property_row(item)
            columns = ", ".join(row)
            marks = ", ".join(["%s"] * len(row))
            updates = ", ".join(f"{name} = VALUES({name})" for name in row if name != "property_id")
            cursor.execute(f"INSERT INTO properties ({columns}) VALUES ({marks}) ON DUPLICATE KEY UPDATE {updates}",
                           list(row.values()))
            cursor.execute("DELETE FROM property_amenities WHERE property_id = %s", (item["property_id"],))
            cursor.executemany("INSERT INTO property_amenities (property_id, amenity) VALUES (%s, %s)",
                               [(item["property_id"], amenity) for amenity in item["amenities"]])
    connection.commit()
    return len(items)


def seed_features(database, pool: dict[str, Any]) -> int:
    written = 0
    for item in pool["properties"]:
        property_id = item["property_id"]
        existing = database["property_features"].find_one({"property_id": property_id}, {"source": 1})
        if existing is not None and existing.get("source") != SOURCE:
            raise SystemExit(f"property_features for {property_id} is not synthetic; refusing to overwrite it")
        document = make_features(property_id, host_of(property_id)) | {"updated_datetime": datetime.now(UTC)}
        database["property_features"].update_one({"property_id": property_id}, {"$set": document}, upsert=True)
        written += 1
    return written


def main(argv: list[str] | None = None) -> int:
    import pymysql
    from pymongo import MongoClient

    from ..config import load_settings

    parser = argparse.ArgumentParser(prog="python -m app.harness.benchmark_seed")
    parser.add_argument("--mysql-port", type=int, default=int(os.getenv("BENCHMARK_MYSQL_PORT", "3317")))
    args = parser.parse_args(argv)
    pool = load_pool()
    connection = pymysql.connect(host=os.getenv("MYSQL_HOST", "127.0.0.1"), port=args.mysql_port,
                                 user="property_svc", password=os.getenv("PROPERTY_DB_PASSWORD", "dev_property_pw"),
                                 database="property_db", connect_timeout=3)
    try:
        properties = seed_mysql(connection, pool)
    finally:
        connection.close()
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        features = seed_features(client[settings.mongo_db], pool)
    finally:
        client.close()
    print(json.dumps({"dataset_id": pool["dataset_id"], "mysql_port": args.mysql_port,
                      "properties": properties, "property_features": features}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
