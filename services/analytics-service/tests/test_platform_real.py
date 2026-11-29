"""US-24 part 2 against REAL Kafka and REAL MongoDB. Skipped when either is not reachable.

Lag is checked against a number we know exactly: we publish N messages, a group commits K of them, so lag must be N-K.
"""
from __future__ import annotations

import os
import time
import uuid
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

pytest.importorskip("pymongo")
ck = pytest.importorskip("confluent_kafka")

from app.config import Settings  # noqa: E402
from app.events.kafka_stats import ConfluentKafkaStats  # noqa: E402
from app.store.mongo import MongoStore  # noqa: E402
from event_contracts import sample_envelope  # noqa: E402
from platform_kit import ValidatingProducer, build_dlq_envelope  # noqa: E402

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "127.0.0.1:9092")
SETTINGS = Settings(mongo_url=os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018"), mongo_timeout_ms=1500)
TOPIC = "property.updated"


@pytest.fixture
def stack():
    from confluent_kafka.admin import AdminClient

    try:
        topics = AdminClient({"bootstrap.servers": BOOTSTRAP}).list_topics(timeout=3).topics
        store = MongoStore.connect(replace(SETTINGS, mongo_db=f"platform_test_{uuid.uuid4().hex}"))
        store.event_log.database.client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Kafka or MongoDB not reachable: {exc}")
    if TOPIC not in topics or f"{TOPIC}.dlq" not in topics:
        pytest.skip("topics missing: run `make topics`")
    try:
        yield store
    finally:
        database = store.event_log.database
        database.client.drop_database(database.name)
        database.client.close()


def test_lag_equals_published_minus_committed_and_dlq_count_grows_by_what_we_dead_letter(stack):
    group = f"it-lag-{uuid.uuid4().hex[:8]}"
    stats = ConfluentKafkaStats(BOOTSTRAP)
    dlq_before = stats.snapshot()["dlq_count"]
    consumer = ck.Consumer({"bootstrap.servers": BOOTSTRAP, "group.id": group, "enable.auto.commit": False,
                            "auto.offset.reset": "latest"})
    assigned = []
    consumer.subscribe([TOPIC], on_assign=lambda c, p: assigned.append(p))
    deadline = time.monotonic() + 20
    while not assigned and time.monotonic() < deadline:
        consumer.poll(0.3)
    assert assigned, "consumer never joined the group"
    producer = ValidatingProducer(BOOTSTRAP, "platform-test")
    for i in range(6):
        producer.publish(TOPIC, sample_envelope(TOPIC, idempotency_key=f"{group}-{i}"))
    dlq = build_dlq_envelope(source_topic=TOPIC, partition=0, offset=0, consumer_group=group, attempts=3,
                             failure_class="TRANSIENT_EXHAUSTED", failure_reason="boom", raw_value=b"x", actor_id="svc-t")
    producer.publish(f"{TOPIC}.dlq", {**dlq, "idempotency_key": f"{group}-dlq"})
    producer.flush()
    got = 0
    while got < 4 and time.monotonic() < deadline + 20:  # read and commit exactly 4 of the 6
        m = consumer.poll(1)
        if m is not None and not m.error():
            got += 1
            consumer.commit(message=m, asynchronous=False)
    assert got == 4
    snap = stats.snapshot()
    consumer.close()
    mine = [r for r in snap["consumer_lag"] if r["group"] == group]
    assert mine == [{"group": group, "topic": TOPIC, "lag": 2}]
    assert snap["dlq_count"] == dlq_before + 1


def test_the_window_query_reads_real_event_and_step_rows(stack):
    store, run = stack, f"trace-it{uuid.uuid4().hex[:10]}"
    now = datetime.now(UTC)
    base = {"trace_id": run, "topic": "property.viewed"}
    store.event_log.insert_many([
        {**base, "idempotency_key": f"{run}-1", "timestamp": now - timedelta(minutes=1)},
        {**base, "idempotency_key": f"{run}-2", "timestamp": now - timedelta(minutes=500)},
    ])
    store.write_step({"trace_id": run, "timestamp": (now - timedelta(minutes=1)).isoformat(), "event_type": "x",
                      "service": "t", "status": "REJECTED", "latency_ms": 2.0, "error": "e"})
    try:
        events, steps = store.window(now, 60)
        assert sum(1 for e in events if e["timestamp"] > now - timedelta(minutes=60)) >= 1
        mine = [s for s in steps if s["status"] == "REJECTED"]
        assert mine and all(set(s) == {"status", "latency_ms", "timestamp"} for s in steps)
        assert not any(e["timestamp"] < now - timedelta(minutes=60) for e in events)  # old row filtered out in Mongo
    finally:
        store.event_log.delete_many({"trace_id": run})
        store.step_log.delete_many({"trace_id": run})
