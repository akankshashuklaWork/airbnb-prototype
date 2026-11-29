"""US-24 part 1 against REAL Kafka and REAL MongoDB (REQ-ANL-03). Skipped when either is not reachable.

    docker compose up -d --wait kafka   and   MONGO_PORT=27018 docker compose up -d --wait mongo
    make topics        (once)
"""
from __future__ import annotations

import json
import os
import threading
import uuid
from dataclasses import replace

import pytest

pytest.importorskip("pymongo")
confluent_kafka = pytest.importorskip("confluent_kafka")

from app.config import Settings  # noqa: E402
from app.logger.event_log import EventLogWriter, ensure_indexes  # noqa: E402
from app.store.mongo import MongoStore  # noqa: E402
from event_contracts import sample_envelope  # noqa: E402
from platform_kit import ConsumerRunner, ValidatingProducer, build_dlq_envelope  # noqa: E402

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "127.0.0.1:9092")
SETTINGS = Settings(mongo_url=os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018"), mongo_timeout_ms=1500)
TOPICS = ["property.viewed", "property.updated", "booking.requested", "property.viewed.dlq"]


@pytest.fixture
def stack():
    from confluent_kafka.admin import AdminClient

    try:
        topics = AdminClient({"bootstrap.servers": BOOTSTRAP}).list_topics(timeout=3).topics
        store = MongoStore.connect(replace(SETTINGS, mongo_db=f"event_log_test_{uuid.uuid4().hex}"))
        store.event_log.database.client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Kafka or MongoDB not reachable: {exc}")
    if not set(TOPICS) <= set(topics):
        pytest.skip("topics missing: run `make topics`")
    run = f"it{uuid.uuid4().hex[:10]}"
    try:
        yield run, store
    finally:
        database = store.event_log.database
        database.client.drop_database(database.name)
        database.client.close()


def end_offsets():
    c = confluent_kafka.Consumer({"bootstrap.servers": BOOTSTRAP, "group.id": f"probe-{uuid.uuid4().hex[:6]}"})
    try:
        out = {}
        for t in TOPICS:
            parts = c.list_topics(t, timeout=5).topics[t].partitions
            out[t] = sum(c.get_watermark_offsets(confluent_kafka.TopicPartition(t, p), timeout=5)[1] for p in parts)
        return out
    finally:
        c.close()


def test_every_message_lands_once_and_the_count_equals_what_the_broker_gained(stack):
    run, store = stack
    ensure_indexes(store.event_log)
    writer = EventLogWriter(store.event_log)
    runner = ConsumerRunner(BOOTSTRAP, f"it-logger-{run}", TOPICS, writer, auto_offset_reset="latest")
    runner.wait_for_assignment()  # join first, so only this test's messages are read
    before = end_offsets()
    producer = ValidatingProducer(BOOTSTRAP, "analytics-logger-test")
    sent = {"property.viewed": 4, "property.updated": 3, "booking.requested": 2}
    for topic, n in sent.items():
        for i in range(n):
            tag = f"{run}-{topic}-{i}"
            producer.publish(topic, sample_envelope(topic, trace_id=f"trace-{run}-{i}", idempotency_key=tag))
    dlq = build_dlq_envelope(source_topic="property.viewed", partition=0, offset=1, consumer_group="g", attempts=3,
                             failure_class="TRANSIENT_EXHAUSTED", failure_reason="boom", raw_value=b"x", actor_id="svc-t")
    dlq = {**dlq, "trace_id": f"trace-{run}-dlq", "idempotency_key": f"{run}-dlq"}
    producer.publish("property.viewed.dlq", dlq)
    producer.flush()
    gained = {t: end_offsets()[t] - before[t] for t in TOPICS}
    assert gained == {**sent, "property.viewed.dlq": 1}

    stop = threading.Event()
    threading.Timer(25, stop.set).start()
    seen = lambda: store.event_log.count_documents({"trace_id": {"$regex": f"^trace-{run}"}})  # noqa: E731
    t = threading.Thread(target=lambda: runner.run(lambda: stop.is_set() or seen() >= sum(gained.values())))
    t.start()
    t.join(30)
    stop.set()
    runner.close()
    for topic, n in gained.items():
        assert store.event_log.count_documents({"topic": topic, "trace_id": {"$regex": f"^trace-{run}"}}) == n
    assert store.event_log.find_one({"topic": "property.viewed.dlq", "trace_id": f"trace-{run}-dlq"})["is_dlq"] is True


def test_the_same_message_stored_twice_is_one_row_in_real_mongo(stack):
    run, store = stack
    ensure_indexes(store.event_log)

    value = json.dumps(sample_envelope("property.viewed", idempotency_key=f"{run}-d", trace_id=f"trace-{run}-d")).encode()

    class M:
        topic = lambda s: "property.viewed"  # noqa: E731
        partition = lambda s: 0  # noqa: E731
        offset = lambda s: 9  # noqa: E731
        value = lambda s: value  # noqa: E731

    w = EventLogWriter(store.event_log)
    assert (w.process(M()), w.process(M())) == ("STORED", "DUPLICATE")
    assert store.event_log.count_documents({"idempotency_key": f"{run}-d"}) == 1
    assert [r["source"] for r in store.timeline(f"trace-{run}-d")] == ["event_log"]
