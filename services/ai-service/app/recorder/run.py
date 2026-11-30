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
