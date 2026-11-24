"""US-24 part 2 tests: GET /analytics/platform (REQ-ANL-06). Fakes here; real Kafka/Mongo in test_platform_real.py."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("fastapi")

from app.config import Settings  # noqa: E402
from app.domain.platform import summarize  # noqa: E402
from app.main import create_analytics_app  # noqa: E402
from fakes import FakeKafkaStats, MemoryStore  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from test_ingest import FakeKafka, bearer, make_app  # noqa: E402

NOW = datetime(2026, 11, 24, 12, 30, 40, tzinfo=UTC)


def ev(topic, minutes_ago, seconds=0):
    return {"topic": topic, "timestamp": NOW - timedelta(minutes=minutes_ago, seconds=seconds)}


def st(status, latency=None, minutes_ago=1):
    return {"status": status, "latency_ms": latency, "timestamp": NOW - timedelta(minutes=minutes_ago)}


def make(store=None, stats=None):
    store, stats = store or MemoryStore(), stats or FakeKafkaStats()
    app = make_app(FakeKafka(), [], store)
    app.state.kafka_stats, app.state.clock = stats, lambda: NOW
    return TestClient(app, raise_server_exceptions=False), store, stats


def get(client, qs="", role="guest"):
    return client.get(f"/analytics/platform{qs}", headers=bearer("guest-1", role))


def test_events_are_counted_per_topic_inside_the_window_only():
    out = summarize([ev("a", 1), ev("a", 5), ev("b", 2), ev("a", 90)], [], NOW, 60)
    assert out["events_by_topic"] == {"a": 2, "b": 1}


def test_throughput_has_one_entry_per_minute_with_zeros_for_quiet_minutes():
    out = summarize([ev("a", 0), ev("a", 0, 20), ev("a", 3)], [], NOW, 5)
    series = out["throughput_per_min"]
    assert [p["count"] for p in series] == [0, 1, 0, 0, 2] and len(series) == 5
    assert series[-1]["minute"] == "2026-11-24T12:30:00Z"


def test_a_retry_is_a_failed_attempt_that_was_not_the_last_one():
    steps = [st("ATTEMPT_FAILED")] * 5 + [st("DLQ_TRANSIENT_EXHAUSTED")] * 2
    assert summarize([], steps, NOW, 60)["retry_count"] == 3
    assert summarize([], [st("DLQ_TRANSIENT_EXHAUSTED")], NOW, 60)["retry_count"] == 0  # never negative


def test_rejected_envelopes_count_ingest_and_consumer_rejections():
    steps = [st("REJECTED")] * 10 + [st("REJECTED_ENVELOPE")] * 2 + [st("PUBLISHED")]
    assert summarize([], steps, NOW, 60)["rejected_envelopes"] == 12


def test_average_latency_ignores_rows_without_one_and_is_null_when_there_are_none():
    assert summarize([], [st("OK", 10), st("OK", 20), st("OK")], NOW, 60)["avg_workflow_latency_ms"] == 15.0
    assert summarize([], [st("OK")], NOW, 60)["avg_workflow_latency_ms"] is None


def test_the_endpoint_returns_every_field_the_spec_lists_plus_the_broker_numbers():
    client, store, _ = make(stats=FakeKafkaStats([{"group": "g", "topic": "t", "lag": 4}], dlq=7))
    store.events += [ev("property.viewed", 1)]
    store.steps += [st("REJECTED"), st("PUBLISHED", 5)]
    data = get(client).json()["data"]
    assert {"events_by_topic", "throughput_per_min", "consumer_lag", "retry_count", "dlq_count", "rejected_envelopes",
            "avg_workflow_latency_ms"} <= set(data)
    lag = [{"group": "g", "topic": "t", "lag": 4}]
    assert (data["consumer_lag"], data["dlq_count"], data["kafka_available"]) == (lag, 7, True)
    assert data["events_by_topic"] == {"property.viewed": 1} and data["rejected_envelopes"] == 1
    assert data["window_minutes"] == 60


def test_minutes_changes_the_window_and_must_be_in_range():
    client, store, _ = make()
    store.events += [ev("a", 30)]
    assert get(client, "?minutes=10").json()["data"]["events_by_topic"] == {}
    assert get(client, "?minutes=45").json()["data"]["events_by_topic"] == {"a": 1}
    assert [get(client, f"?minutes={m}").status_code for m in (0, 1441, "x")] == [422, 422, 422]


def test_a_broker_outage_gives_nulls_not_zeros_and_the_rest_still_works():
    client, store, stats = make()
    stats.down = True
    store.events += [ev("a", 1)]
    data = get(client).json()["data"]
    assert (data["consumer_lag"], data["dlq_count"], data["kafka_available"]) == (None, None, False)
    assert data["events_by_topic"] == {"a": 1}


def test_a_database_outage_is_503():
    client, store, _ = make()
    store.down = True
    r = get(client)
    assert r.status_code == 503 and r.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_a_signed_in_caller_is_needed_and_any_role_will_do():
    client, _, _ = make()
    assert client.get("/analytics/platform").status_code == 401
    assert all(get(client, role=r).status_code == 200 for r in ("guest", "host", "service"))


def test_creating_the_app_with_defaults_opens_no_connection():
    create_analytics_app(settings=Settings(kafka_bootstrap="127.0.0.1:1", mongo_url="mongodb://127.0.0.1:1"))
