import importlib.util
import json
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

import pytest
from event_contracts import make_envelope, validate_envelope
from platform_kit import ConsumerRunner, Outcome, StepLogger
from pymongo import MongoClient

SPEC = importlib.util.spec_from_file_location("reservation_facts", Path(__file__).parents[1] / "reservation_facts.py")
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)
QUIET = StepLogger("facts-test", sink=lambda _: None)


class Message:
    def __init__(self, envelope, topic=None):
        self.raw = json.dumps(envelope).encode() if isinstance(envelope, dict) else envelope
        self.name = topic or envelope["event_type"]

    def topic(self): return self.name
    def partition(self): return 0
    def offset(self): return 0
    def value(self): return self.raw
    def error(self): return None


def event(reservation_id, cancelled=False):
    topic = "booking.cancelled" if cancelled else "booking.approved"
    payload = {"reservation_id": reservation_id, "property_id": "property-test", "guest_id": "guest-test",
               "host_id": "host-test", "check_in": "2026-01-01", "check_out": "2026-01-03"}
    if cancelled:
        payload.update(previous_status="CONFIRMED", cancelled_by="host", nights_released=True)
    else:
        payload.update(guest_count=1, total=200, nights=2, city="Test", instant_book=False, approved_by="host")
    return make_envelope(topic, "reservation", reservation_id, payload, actor_id="host-test",
                         idempotency_key=topic + "-" + reservation_id)


@pytest.fixture
def store():
    client = MongoClient(os.getenv("MONGO_URL", "mongodb://127.0.0.1:27017"), serverSelectionTimeoutMS=1500)
    try:
        client.admin.command("ping")
    except Exception as exc:
        client.close()
        pytest.skip(f"MongoDB not reachable: {exc}")
    name = "test_review_facts_" + uuid4().hex
    try:
        facts = worker.ReservationFacts(client[name].reservation_facts)
        facts.ensure_indexes()
        yield facts
    finally:
        client.drop_database(name)
        client.close()


def processor(store, dead_letters=None):
    def publish(topic, envelope):
        validate_envelope(envelope, topic)
        if dead_letters is not None:
            dead_letters.append((topic, envelope))
    return worker.build_processor(store, publish, step_logger=QUIET, sleep=lambda _: None)


@pytest.mark.parametrize("cancel_first", [False, True])
def test_cancellation_is_terminal_in_either_topic_order_and_on_replay(store, cancel_first):
    reservation_id = "reservation-" + uuid4().hex
    approved, cancelled = event(reservation_id), event(reservation_id, True)
    history = [cancelled, approved] if cancel_first else [approved, cancelled]
    proc = processor(store)
    assert [proc.process(Message(e)) for e in history] == [Outcome.PROCESSED] * 2
    before = store.collection.find_one({"reservation_id": reservation_id})
    assert before["status"] == "CANCELLED"
    assert before["property_id"] == "property-test" and before["check_out"] == "2026-01-03"
    assert [proc.process(Message(e)) for e in reversed(history)] == [Outcome.DUPLICATE_SKIPPED] * 2
    assert store.collection.find_one({"reservation_id": reservation_id}) == before
    assert store.collection.count_documents({}) == 1


def test_atomic_duplicate_race_changes_document_once(store):
    approved = event("reservation-" + uuid4().hex)
    start = threading.Barrier(10)

    def apply(_):
        start.wait(timeout=10)
        return store.apply(approved)

    with ThreadPoolExecutor(max_workers=10) as pool:
        assert sorted(pool.map(apply, range(10))) == [False] * 9 + [True]
    document = store.collection.find_one({})
    assert document["status"] == "CONFIRMED" and len(document["processed_events"]) == 1


def test_concurrent_approval_and_cancellation_never_resurrect(store):
    for _ in range(10):
        reservation_id = "reservation-" + uuid4().hex
        start = threading.Barrier(2)

        def apply(envelope, barrier=start):
            barrier.wait(timeout=10)
            return store.apply(envelope)

        with ThreadPoolExecutor(max_workers=2) as pool:
            assert all(pool.map(apply, [event(reservation_id), event(reservation_id, True)]))
        document = store.collection.find_one({"reservation_id": reservation_id})
        assert document["status"] == "CANCELLED" and len(document["processed_events"]) == 2


def test_failed_write_does_not_mark_done_and_replay_succeeds(store, monkeypatch):
    approved = event("reservation-" + uuid4().hex)
    original = store.collection.update_one

    def fail(*args, **kwargs):
        raise RuntimeError("injected write failure")

    monkeypatch.setattr(store.collection, "update_one", fail)
    with pytest.raises(RuntimeError, match="write failure"):
        store.apply(approved)
    assert not store.is_done(worker.GROUP, approved["idempotency_key"])
    monkeypatch.setattr(store.collection, "update_one", original)
    assert processor(store).process(Message(approved)) == Outcome.PROCESSED
    assert store.is_done(worker.GROUP, approved["idempotency_key"])


def test_invalid_payload_dead_letters_without_fact_or_marker(store):
    approved = event("reservation-" + uuid4().hex)
    approved["payload"]["check_out"] = "2026-02-30"
    dead_letters = []
    assert processor(store, dead_letters).process(Message(approved)) == Outcome.DLQ
    assert dead_letters[0][0] == "booking.approved.dlq"
    assert store.collection.count_documents({}) == 0


def test_consumer_commits_only_after_fact_is_durable(store):
    approved = event("reservation-" + uuid4().hex)
    message = Message(approved)

    class Consumer:
        committed = False

        def subscribe(self, topics, on_assign):
            assert topics == worker.TOPICS

        def poll(self, _):
            return message

        def commit(self, *, message, asynchronous):
            assert not asynchronous
            assert store.is_done(worker.GROUP, approved["idempotency_key"])
            assert store.collection.find_one({})["status"] == "CONFIRMED"
            self.committed = True

    consumer = Consumer()
    runner = ConsumerRunner("unused", worker.GROUP, worker.TOPICS, processor(store), consumer=consumer)
    assert runner.run(lambda: False, max_messages=1) == 1
    assert consumer.committed


def test_failed_dlq_publish_does_not_allow_offset_commit(store):
    def fail(*_):
        raise RuntimeError("broker unavailable")

    proc = worker.build_processor(store, fail, step_logger=QUIET, sleep=lambda _: None)
    with pytest.raises(RuntimeError, match="broker unavailable"):
        proc.process(Message(b"not json", topic="booking.cancelled"))
    assert store.collection.count_documents({}) == 0
