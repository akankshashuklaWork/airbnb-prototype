"""Run the recorder, from services/ai-service:

    PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src \
      ../../.venv/bin/python -m app.recorder.run

Env: KAFKA_BOOTSTRAP, MONGO_URL, MONGO_DB. Ctrl+C stops it after the current message is stored and committed.
"""
from __future__ import annotations

import signal
import threading

from platform_kit import ConsumerRunner, InMemoryIdempotencyStore, MessageProcessor, ValidatingProducer

from ..config import load_settings
from .handler import Recorder
from .store import MongoRecorderStore

GROUP, SERVICE = "ai-recorder", "ai-recorder"
TOPICS = ["ai.requests", "debate.round.0", "debate.round.1", "debate.round.2", "ai.results"]


def main() -> None:
    from pymongo import MongoClient

    settings = load_settings()
    store = MongoRecorderStore(MongoClient(settings.mongo_url, tz_aware=True)[settings.mongo_db])
    store.ensure_indexes()
    producer = ValidatingProducer(settings.kafka_bootstrap, SERVICE)
    # Storing is idempotent by itself (unique idempotency_key), so no separate "already done" memory is needed.
    processor = MessageProcessor(
        group_id=GROUP, service_name=SERVICE, handler=Recorder(store).handle, dedupe=InMemoryIdempotencyStore(),
        dlq_publisher=lambda topic, envelope: producer.publish(topic, envelope, flush=True), record_after_success=False,
    )
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    runner = ConsumerRunner(settings.kafka_bootstrap, GROUP, TOPICS, processor)
    try:
        runner.run(stop.is_set)
    finally:
        runner.close()
        print(dict(processor.stats))


if __name__ == "__main__":
    main()
