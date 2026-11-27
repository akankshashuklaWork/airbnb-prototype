"""Run the booking-worker (consumes booking.requested), from services/booking-service:

    PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src \
      ../../.venv/bin/python -m app.worker.run

Env: KAFKA_BOOTSTRAP, PROPERTY_SERVICE_URL (http://localhost:8002), MYSQL_HOST, MYSQL_PORT, BOOKING_DB_PASSWORD,
BOOKING_WORKER_GROUP (default booking-worker),
BOOKING_SESSION_TIMEOUT_MS (10000: how long a crashed worker holds its partitions before a replacement takes over).
Run up to 3 copies (same group): Kafka splits the partitions between them (REQ-KAF scaling). Ctrl+C stops after the
current message is saved and its offset committed, so nothing is lost or half-done.
"""

from __future__ import annotations

import signal
import threading

from platform_kit import ConsumerRunner

from ..config import load_settings
from .factory import TOPIC, build_processor


def main() -> None:
    settings = load_settings()
    processor = build_processor(settings)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    runner = ConsumerRunner(
        settings.kafka_bootstrap,
        settings.worker_group,
        [TOPIC],
        processor,
        extra_config={
            "session.timeout.ms": settings.session_timeout_ms,
            "heartbeat.interval.ms": settings.session_timeout_ms // 4,
        },
    )
    try:
        runner.run(stop.is_set)
    finally:
        runner.close()
        print(dict(processor.stats))


if __name__ == "__main__":
    main()
