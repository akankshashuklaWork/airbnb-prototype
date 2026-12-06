"""ai-features: the process that keeps `property_features` up to date from booking and review events.

    python -m app.features.run        (env: KAFKA_BOOTSTRAP, MONGO_URL, MONGO_DB, REVIEW_URL)

A new consumer group starts from the earliest offset, so the events Kafka still holds are replayed once
(FEATURES_OFFSET_RESET=latest skips that, for a test stack whose databases do not hold those events' reservations).
"""
from __future__ import annotations

import os
import signal
import threading

from platform_kit import ConsumerRunner, InMemoryIdempotencyStore, MessageProcessor, ValidatingProducer

from ..config import load_settings
from .handler import TOPICS, FeatureBuilder, HttpReviewReader
from .store import MongoFeatureStore

GROUP, SERVICE = "ai-features", "ai-features"


def main() -> None:
    from pymongo import MongoClient

    settings = load_settings()
    store = MongoFeatureStore(MongoClient(settings.mongo_url, tz_aware=True)[settings.mongo_db])
    store.ensure_indexes()
    builder = FeatureBuilder(store, HttpReviewReader(os.getenv("REVIEW_URL", "http://127.0.0.1:8005")))
    producer = ValidatingProducer(settings.kafka_bootstrap, SERVICE)
    processor = MessageProcessor(
        group_id=GROUP, service_name=SERVICE, handler=builder.handle, dedupe=InMemoryIdempotencyStore(),
        dlq_publisher=lambda topic, envelope: producer.publish(topic, envelope, flush=True), record_after_success=False,
    )
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    runner = ConsumerRunner(settings.kafka_bootstrap, GROUP, TOPICS, processor,
                            extra_config={"auto.offset.reset": os.getenv("FEATURES_OFFSET_RESET", "earliest")})
    try:
        runner.run(stop.is_set)
    finally:
        runner.close()
        print(dict(processor.stats))


if __name__ == "__main__":
    main()
