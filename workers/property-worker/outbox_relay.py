"""property-worker: outbox relay for property_db (US-14). Publishes property.updated / availability.updated /
property.saved rows written by property-service. Run ONE instance per database (see platform_kit/outbox.py).

    PYTHONPATH=shared/event-contracts/src:shared/platform/src .venv/bin/python workers/property-worker/outbox_relay.py

Env: MYSQL_HOST (127.0.0.1), MYSQL_PORT (3307), PROPERTY_DB_PASSWORD, KAFKA_BOOTSTRAP (localhost:9092).
Stop with Ctrl+C: the current batch either commits or rolls back, so nothing is lost or half-marked.
"""
from __future__ import annotations

import os
import signal
import threading

import pymysql
from platform_kit import OutboxRelay, ValidatingProducer

SERVICE = "property-worker"


def connect() -> pymysql.connections.Connection:
    env = os.environ
    return pymysql.connect(
        host=env.get("MYSQL_HOST", "127.0.0.1"), port=int(env.get("MYSQL_PORT", "3307")), user="property_svc",
        password=env.get("PROPERTY_DB_PASSWORD", "dev_property_pw"), database="property_db",
        autocommit=False, connect_timeout=3, ssl_disabled=True,
    )


def main() -> None:
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    producer = ValidatingProducer(os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092"), SERVICE)
    OutboxRelay(connect, producer, service=SERVICE).run_forever(stop=stop)


if __name__ == "__main__":
    main()
