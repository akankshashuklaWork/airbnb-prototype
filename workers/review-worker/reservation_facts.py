"""Project booking facts without letting a late approval resurrect a cancelled reservation.

Run with the shared event-contracts and platform packages on PYTHONPATH. Environment: MONGO_URL,
MONGO_DB (rental_mongo), KAFKA_BOOTSTRAP. Facts are a lagging projection, never review authorization.
The facts and event markers are written in one Mongo document, including on standalone MongoDB.
"""
from __future__ import annotations

import os
import signal
import threading
from collections.abc import Callable
from typing import Any

from platform_kit import ConsumerRunner, MessageProcessor, PermanentError, StepLogger, ValidatingProducer
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError

GROUP = "review-reservation-facts"
SERVICE = "review-worker"
TOPICS = ["booking.approved", "booking.cancelled"]
FACT_FIELDS = ("reservation_id", "property_id", "guest_id", "host_id", "check_in", "check_out")


class ReservationFacts:
    def __init__(self, collection: Any):
        self.collection = collection

    def ensure_indexes(self) -> None:
        self.collection.create_index("reservation_id", unique=True)
        self.collection.create_index([("processed_events.consumer_group", 1), ("processed_events.idempotency_key", 1)])

    def is_done(self, consumer_group: str, idempotency_key: str) -> bool:
        marker = {"consumer_group": consumer_group, "idempotency_key": idempotency_key}
        return self.collection.find_one({"processed_events": {"$elemMatch": marker}}, {"_id": 1}) is not None

    def mark_done(self, consumer_group: str, idempotency_key: str, trace_id: str) -> None:
        raise RuntimeError("Reservation facts and their event marker must be written together")

    def apply(self, envelope: dict[str, Any], group: str = GROUP) -> bool:
        if envelope["event_type"] not in TOPICS:
            raise PermanentError("UNSUPPORTED_RESERVATION_EVENT")
        payload = envelope["payload"]
        marker = {"consumer_group": group, "idempotency_key": envelope["idempotency_key"]}
        facts = {name: payload[name] for name in FACT_FIELDS}
        facts["trace_id"] = envelope["trace_id"]
        status = "CANCELLED" if envelope["event_type"] == "booking.cancelled" else "CONFIRMED"
        prior_markers = {"$ifNull": ["$processed_events", []]}
        # Replays keep the entire document unchanged. New facts and marker are one atomic update.
        update = [{"$replaceWith": {"$cond": [
            {"$in": [{"$literal": marker}, prior_markers]}, "$$ROOT",
            {"$mergeObjects": ["$$ROOT", {"$literal": facts}, {
                "status": {"$cond": [{"$eq": ["$status", "CANCELLED"]}, "CANCELLED", status]},
                "processed_events": {"$concatArrays": [prior_markers, {"$literal": [marker]}]},
            }]},
        ]}}]
        query = {"reservation_id": payload["reservation_id"]}
        try:
            result = self.collection.update_one(query, update, upsert=True)
        except DuplicateKeyError:
            # Two first deliveries may both try to insert. The unique reservation index chooses one;
            # the other applies its status and dedupe condition to that now-existing document.
            result = self.collection.update_one(query, update)
        return result.upserted_id is not None or result.modified_count == 1


def build_processor(store: ReservationFacts, dlq_publisher: Callable[[str, dict[str, Any]], None], *, group: str = GROUP,
                    step_logger: StepLogger | None = None,
                    sleep: Callable[[float], None] | None = None) -> MessageProcessor:
    return MessageProcessor(
        group_id=group, service_name=SERVICE, handler=lambda envelope, _msg: store.apply(envelope, group),
        dedupe=store, dlq_publisher=dlq_publisher, step_logger=step_logger,
        record_after_success=False, **({"sleep": sleep} if sleep is not None else {}),
    )


def main() -> None:
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    bootstrap = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
    producer = ValidatingProducer(bootstrap, SERVICE)
    with MongoClient(os.getenv("MONGO_URL", "mongodb://127.0.0.1:27017"), serverSelectionTimeoutMS=3000) as client:
        store = ReservationFacts(client[os.getenv("MONGO_DB", "rental_mongo")].reservation_facts)
        store.ensure_indexes()
        processor = build_processor(store, lambda topic, env: producer.publish(topic, env, flush=True))
        runner = ConsumerRunner(bootstrap, GROUP, TOPICS, processor)
        try:
            runner.run(stop.is_set)
        finally:
            runner.close()


if __name__ == "__main__":
    main()
