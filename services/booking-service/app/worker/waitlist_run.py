from __future__ import annotations

import logging
import threading

import pymysql
from platform_kit import ConsumerRunner, PermanentError, TransientError

from ..config import load_settings
from .waitlist_factory import GROUP, TOPICS, build_processor

log = logging.getLogger("booking-service.waitlist-worker")


def _sweep(worker, stop: threading.Event) -> None:
    while not stop.wait(1):
        try:
            worker.sweep()
        except (TransientError, PermanentError, TimeoutError, pymysql.MySQLError) as exc:
            log.warning("Waitlist sweep will retry: %s", type(exc).__name__)


def main() -> None:
    settings = load_settings()
    processor, worker, _repository = build_processor(settings)
    stop = threading.Event()
    sweeper = threading.Thread(target=_sweep, args=(worker, stop), daemon=True)
    sweeper.start()
    runner = ConsumerRunner(
        settings.kafka_bootstrap,
        GROUP,
        TOPICS,
        processor,
        extra_config={"auto.offset.reset": "earliest"},
    )
    try:
        worker.sweep()
        runner.run(stop.is_set)
    finally:
        stop.set()
        sweeper.join(timeout=2)
        runner.close()


if __name__ == "__main__":
    main()
