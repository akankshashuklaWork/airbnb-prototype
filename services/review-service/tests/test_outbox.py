import time

import pytest
from app.main import Settings, create_review_app
from app.relay import Relay
from app.store import MongoStore
from event_contracts import EnvelopeError, validate_envelope
from fastapi.testclient import TestClient
from helpers import Directory, create, respond


class Producer:
    def __init__(self):
        self.events = []
        self.fail = False

    def publish(self, topic, event):
        validate_envelope(event, topic)
        self.events.append((topic, event))

    def flush(self, timeout):
        if self.fail:
            raise RuntimeError("Broker unavailable")


def test_broker_failure_restart_preserves_both_pending_slots_and_event_ids(api):
    client, store, _ = api
    review = create(client).json()["data"]
    assert respond(client, review["review_id"]).status_code == 200
    original = store.reviews.find_one({})["outbox"]
    producer = Producer()
    producer.fail = True
    with pytest.raises(RuntimeError):
        Relay(store, producer).run_once()
    assert store.reviews.find_one({})["outbox"] == original
    producer.fail = False
    assert Relay(MongoStore(store.database), producer).run_once() == 2
    assert [topic for topic, _ in producer.events] == ["review.created", "review.created", "review.responded"]
    assert producer.events[0] == producer.events[1]
    assert producer.events[1][1]["idempotency_key"] != producer.events[2][1]["idempotency_key"]
    assert all(slot["published"] for slot in store.reviews.find_one({})["outbox"].values())
    assert Relay(store, producer).run_once() == 0


def test_crash_after_kafka_ack_before_mongo_mark_replays_original_event(api, monkeypatch):
    client, store, _ = api
    create(client)
    producer = Producer()
    real_update = store.reviews.update_one

    def crash(*args, **kwargs):
        raise RuntimeError("Process stopped after Kafka ack")

    monkeypatch.setattr(store.reviews, "update_one", crash)
    with pytest.raises(RuntimeError):
        Relay(store, producer).run_once()
    assert store.reviews.find_one({})["outbox"]["created"]["published"] is False
    monkeypatch.setattr(store.reviews, "update_one", real_update)
    assert Relay(MongoStore(store.database), producer).run_once() == 1
    assert producer.events[0] == producer.events[1]


def test_creation_ack_does_not_overwrite_response_written_during_publication(api):
    client, store, _ = api
    review = create(client).json()["data"]

    class ReplyDuringPublish(Producer):
        def flush(self, timeout):
            if len(self.events) == 1:
                assert respond(client, review["review_id"]).status_code == 200

    producer = ReplyDuringPublish()
    assert Relay(store, producer).run_once() == 1
    saved = store.reviews.find_one({})
    assert saved["response_text"] == "Thank you"
    assert saved["outbox"]["created"]["published"] is True
    assert saved["outbox"]["responded"]["published"] is False
    assert Relay(store, producer).run_once() == 1
    assert [topic for topic, _ in producer.events] == ["review.created", "review.responded"]


def test_relay_validates_persisted_events_before_publish(api):
    client, store, _ = api
    create(client)
    store.reviews.update_one({}, {"$set": {"outbox.created.event.payload.rating": 99}})
    producer = Producer()
    with pytest.raises(EnvelopeError):
        Relay(store, producer).run_once()
    assert producer.events == []
    assert store.reviews.find_one({})["outbox"]["created"]["published"] is False


def test_lifespan_relay_publishes_persisted_review(database):
    store = MongoStore(database)
    producer = Producer()
    app = create_review_app(
        store=store,
        producer=producer,
        directory=Directory(),
        settings=Settings(jwt_secret="test-secret-reviews-with-at-least-32-bytes"),
    )
    with TestClient(app) as client:
        review = create(client).json()["data"]
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and not store.reviews.find_one({})["outbox"]["created"]["published"]:
            time.sleep(0.02)
        assert store.reviews.find_one({})["outbox"]["created"]["published"] is True
        assert producer.events[0][1]["payload"]["review_id"] == review["review_id"]
