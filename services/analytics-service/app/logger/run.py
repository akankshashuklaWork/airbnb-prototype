"""Run the event logger, from services/analytics-service:

    PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src \
      ../../.venv/bin/python -m app.logger.run

Env: KAFKA_BOOTSTRAP (127.0.0.1:9092), MONGO_URL, MONGO_DB.
Ctrl+C stops it after the current message is stored and committed.
"""
from __future__ import annotations

import signal
import threading

from event_contracts import dlq_topic, get_registry
from platform_kit import ConsumerRunner

from ..config import load_settings
from ..store.mongo import MongoStore
from .event_log import GROUP_ID, EventLogWriter, ensure_indexes


def all_topics() -> list[str]:
    names = sorted(get_registry().topics)
    return names + [dlq_topic(n) for n in names]


def main() -> None:
    settings = load_settings()
    store = MongoStore.connect(settings)
    ensure_indexes(store.event_log)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    writer = EventLogWriter(store.event_log)
    runner = ConsumerRunner(settings.kafka_bootstrap, GROUP_ID, all_topics(), writer)
    try:
        runner.run(stop.is_set)
    finally:
        runner.close()
        print(dict(writer.stats))


if __name__ == "__main__":
    main()
