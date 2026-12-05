from __future__ import annotations

import threading
from datetime import datetime

import pytest
from platform_kit import steplog
from platform_kit.steplog import MongoStepWriter, StepLogger, default_sink, stdout_sink


@pytest.fixture(autouse=True)
def fresh_writer(monkeypatch):
    monkeypatch.setattr(steplog, "_mongo_writer", None)


def test_stdout_only_without_the_flag(monkeypatch):
    monkeypatch.delenv("STEP_LOG_MONGO", raising=False)
    monkeypatch.setenv("MONGO_URL", "mongodb://127.0.0.1:1")
    assert default_sink() is stdout_sink
    assert StepLogger("svc").sink is stdout_sink


def test_stdout_only_without_a_mongo_url(monkeypatch):
    monkeypatch.setenv("STEP_LOG_MONGO", "1")
    monkeypatch.delenv("MONGO_URL", raising=False)
    assert default_sink() is stdout_sink


def test_writer_stores_records_with_a_datetime_timestamp():
    stored: list[dict] = []
    writer = MongoStepWriter(stored.append)
    logger = StepLogger("booking-worker", sink=writer)
    logger.log(trace_id="trace-1", event_type="booking.requested", status="PROCESSED", latency_ms=12.345)
    assert writer.flush()
    assert len(stored) == 1
    row = stored[0]
    assert row["trace_id"] == "trace-1" and row["service"] == "booking-worker" and row["latency_ms"] == 12.35
    assert isinstance(row["timestamp"], datetime) and row["timestamp"].tzinfo is not None


def test_a_failing_insert_is_dropped_and_later_records_still_arrive():
    stored: list[dict] = []
    calls = {"n": 0}

    def insert(record):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("mongo down")
        stored.append(record)

    writer = MongoStepWriter(insert)
    writer({"trace_id": "a", "timestamp": "2026-12-04T10:00:00.000Z"})
    writer({"trace_id": "b", "timestamp": "2026-12-04T10:00:01.000Z"})
    assert writer.flush()
    assert [r["trace_id"] for r in stored] == ["b"] and writer.dropped == 1


def test_a_full_buffer_drops_instead_of_blocking_the_caller():
    gate = threading.Event()
    writer = MongoStepWriter(lambda record: gate.wait(5), capacity=1)
    for i in range(5):
        writer({"trace_id": str(i), "timestamp": "2026-12-04T10:00:00.000Z"})
    assert writer.dropped >= 3
    gate.set()
    assert writer.flush()


def test_the_flag_builds_one_shared_writer(monkeypatch):
    pytest.importorskip("pymongo")
    monkeypatch.setenv("STEP_LOG_MONGO", "1")
    monkeypatch.setenv("MONGO_URL", "mongodb://127.0.0.1:1")
    first, second = steplog.mongo_step_writer(), steplog.mongo_step_writer()
    assert isinstance(first, MongoStepWriter) and first is second
    assert default_sink() is not stdout_sink
