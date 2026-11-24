"""US-07 part 3 tests: GET /analytics/trace/{trace_id} (R-8.7). Fake store; real MongoDB is in test_trace_mongo.py."""
from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from datetime import UTC, datetime  # noqa: E402

from app.store.mongo import merge_timeline, to_iso  # noqa: E402
from fakes import MemoryStore  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from test_ingest import FakeKafka, bearer, make_app, view  # noqa: E402


def make(store=None):
    kafka, store = FakeKafka(), store or MemoryStore()
    app = make_app(kafka, [], store)
    return TestClient(app, raise_server_exceptions=False), store, kafka


def trace(client, trace_id, role="guest"):
    return client.get(f"/analytics/trace/{trace_id}", headers=bearer("guest-1", role))


def event(trace_id, ts, **over):
    return {"trace_id": trace_id, "timestamp": ts, "event_type": "booking.requested", "topic": "booking.requested",
            "actor_id": "guest-1", "entity": {"type": "reservation", "id": "r1"}, "idempotency_key": "k", **over}


def step(trace_id, ts, **over):
    return {"trace_id": trace_id, "timestamp": ts, "event_type": "property.viewed", "service": "analytics-service",
            "status": "PUBLISHED", "latency_ms": 1.5, "error": None, **over}


def test_the_timeline_merges_both_logs_in_time_order_with_event_first_on_a_tie():
    rows = merge_timeline(
        [event("t", "2026-11-24T10:00:02.000Z"), event("t", "2026-11-24T10:00:00.000Z", event_type="a")],
        [step("t", "2026-11-24T10:00:02.000Z"), step("t", "2026-11-24T10:00:01.000Z")],
    )
    assert [(r["source"], r["timestamp"][11:19]) for r in rows] == [
        ("event_log", "10:00:00"), ("step_log", "10:00:01"), ("event_log", "10:00:02"), ("step_log", "10:00:02"),
    ]


def test_a_bson_date_and_an_iso_string_sort_together():
    d = datetime(2026, 11, 24, 10, 0, 1, tzinfo=UTC)
    rows = merge_timeline([event("t", "2026-11-24T10:00:02Z")], [step("t", d)])
    assert [r["source"] for r in rows] == ["step_log", "event_log"] and rows[0]["timestamp"] == to_iso(d)


def test_payloads_are_never_in_the_timeline():
    rows = merge_timeline([event("t", "2026-11-24T10:00:00Z", payload={"secret": 1})], [])
    assert "payload" not in rows[0]


def test_a_view_then_its_trace_shows_the_step_the_ingest_logged():
    client, store, _ = make()
    r = view(client)
    tid = r.json()["data"]["trace_id"]
    body = trace(client, tid).json()["data"]
    assert body["trace_id"] == tid and body["count"] == 1
    assert (body["timeline"][0]["source"], body["timeline"][0]["status"]) == ("step_log", "PUBLISHED")


def test_the_trace_includes_events_logged_for_the_same_trace_and_no_others():
    client, store, _ = make()
    store.events += [event("t-1", "2026-11-24T10:00:00Z"), event("t-2", "2026-11-24T10:00:00Z")]
    assert trace(client, "t-1").json()["data"]["count"] == 1


def test_an_unknown_trace_is_an_empty_timeline_not_an_error():
    client, _, _ = make()
    assert trace(client, "nope").json()["data"] == {"trace_id": "nope", "count": 0, "timeline": []}


def test_a_trace_needs_a_signed_in_caller():
    client, _, _ = make()
    assert client.get("/analytics/trace/t").status_code == 401
    assert client.get("/analytics/trace/t", headers={"Authorization": "Bearer junk"}).status_code == 401


@pytest.mark.parametrize("role", ["guest", "host", "service"])
def test_any_role_may_read_a_trace(role):
    client, _, _ = make()
    assert trace(client, "t", role).status_code == 200


def test_an_odd_trace_id_is_422():
    client, _, _ = make()
    assert trace(client, "a" * 65).status_code == 422 and trace(client, "bad%20id").status_code == 422


def test_a_database_outage_is_503_but_ingest_still_works():
    client, store, kafka = make()
    store.down = True
    r = trace(client, "t")
    assert r.status_code == 503 and r.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert view(client).status_code == 202 and len(kafka.sent) == 1
