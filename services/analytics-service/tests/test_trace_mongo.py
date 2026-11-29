"""US-07 part 3 against a REAL MongoDB. Skipped when none is reachable.

Start one:  MONGO_PORT=27018 docker compose up -d --wait mongo    then   MONGO_URL=mongodb://127.0.0.1:27018 pytest ...
"""
from __future__ import annotations

import os
import uuid
from dataclasses import replace
from datetime import UTC, datetime

import pytest

pytest.importorskip("fastapi")
pymongo = pytest.importorskip("pymongo")

from app.config import Settings  # noqa: E402
from app.store.mongo import MongoStore  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from test_ingest import FakeKafka, bearer, make_app, view  # noqa: E402

URL = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
SETTINGS = Settings(mongo_url=URL, mongo_timeout_ms=1500)


@pytest.fixture
def store():
    s = MongoStore.connect(replace(SETTINGS, mongo_db=f"trace_test_{uuid.uuid4().hex}"))
    try:
        s.step_log.database.client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"MongoDB not reachable on {URL}: {exc}")
    s.step_log.create_index("timestamp", expireAfterSeconds=14 * 86400)
    s.created = []
    try:
        yield s
    finally:
        database = s.event_log.database
        database.client.drop_database(database.name)
        database.client.close()


def test_the_step_log_row_is_stored_with_a_real_date_so_the_ttl_index_can_expire_it(store):
    client = TestClient(make_app(FakeKafka(), [], store))
    tid = view(client).json()["data"]["trace_id"]
    store.created.append(tid)
    row = store.step_log.find_one({"trace_id": tid})
    assert isinstance(row["timestamp"], datetime) and row["service"] == "analytics-service"
    ttl = [i for i in store.step_log.list_indexes() if "expireAfterSeconds" in i]
    assert ttl and ttl[0]["key"].get("timestamp") == 1


def test_the_trace_merges_event_log_and_step_log_from_real_collections(store):
    tid = f"it-{uuid.uuid4().hex[:12]}"
    store.created.append(tid)
    t0 = datetime(2026, 11, 24, 10, 0, 0, tzinfo=UTC)
    store.event_log.insert_many([
        {"trace_id": tid, "timestamp": t0.isoformat(), "event_type": "booking.requested", "topic": "booking.requested",
         "actor_id": "guest-1", "entity": {"type": "reservation", "id": "r1"}, "idempotency_key": f"{tid}-1",
         "payload": {"private": "x"}},
        {"trace_id": tid, "timestamp": datetime(2026, 11, 24, 10, 0, 2, tzinfo=UTC), "event_type": "booking.pending",
         "topic": "booking.pending", "actor_id": "svc", "entity": {"type": "reservation", "id": "r1"},
         "idempotency_key": f"{tid}-2", "payload": {}},
    ])
    store.write_step({"trace_id": tid, "timestamp": "2026-11-24T10:00:01.000Z", "event_type": "booking.requested",
                      "service": "booking-service", "status": "OK", "latency_ms": 4.0, "error": None})
    client = TestClient(make_app(FakeKafka(), [], store))
    r = client.get(f"/analytics/trace/{tid}", headers=bearer("guest-1", "guest"))
    rows = r.json()["data"]["timeline"]
    assert r.status_code == 200 and [(x["source"], x["event_type"]) for x in rows] == [
        ("event_log", "booking.requested"), ("step_log", "booking.requested"), ("event_log", "booking.pending")]
    assert all("payload" not in x and "_id" not in x for x in rows)


def test_a_dead_mongo_gives_503_on_the_trace_and_ingest_still_publishes():
    dead = MongoStore.connect(Settings(mongo_url="mongodb://127.0.0.1:1", mongo_timeout_ms=300))
    kafka = FakeKafka()
    client = TestClient(make_app(kafka, [], dead), raise_server_exceptions=False)
    assert client.get("/analytics/trace/t", headers=bearer("guest-1", "guest")).status_code == 503
    assert view(client).status_code == 202 and len(kafka.sent) == 1
