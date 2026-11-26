"""Run the booking outbox relay (publishes booking.pending / booking.rejected), from services/booking-service:

    PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src \
      ../../.venv/bin/python -m app.worker.relay

Run ONE copy per database (see platform_kit/outbox.py): two relays would only wait on each other's row locks.
Env: KAFKA_BOOTSTRAP, MYSQL_HOST, MYSQL_PORT, BOOKING_DB_PASSWORD. Ctrl+C stops it between batches.
"""

from __future__ import annotations

import signal
import threading

from platform_kit import OutboxRelay, ValidatingProducer

from ..config import load_settings
from ..repository.reservations_mysql import MySQLReservationRepository
from .factory import SERVICE


def main() -> None:
    settings = load_settings()
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    repo = MySQLReservationRepository(settings)
    OutboxRelay(repo.connect, ValidatingProducer(settings.kafka_bootstrap, SERVICE), service=SERVICE).run_forever(stop=stop)


if __name__ == "__main__":
    main()
