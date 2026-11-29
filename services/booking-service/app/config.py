"""Settings read from environment variables (see .env.example). Nothing secret is hard-coded except a dev-only default."""
from __future__ import annotations

import os
from dataclasses import dataclass

BOOKING_DB_NAME = "booking_db"


@dataclass(frozen=True)
class Settings:
    jwt_secret: str = "change-me-dev-only"  # must equal user-service's JWT_SECRET so its tokens verify here
    kafka_bootstrap: str = "localhost:9092"
    property_service_url: str = "http://localhost:8002"  # the worker asks it about listings and free dates
    review_service_url: str = "http://localhost:8005"
    session_timeout_ms: int = 10_000  # a crashed worker is replaced after this long (the Kafka default is 45 s)
    worker_group: str = "booking-worker"  # the booking-worker's Kafka consumer group (one per environment or test)
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3307
    mysql_user: str = "booking_svc"
    mysql_password: str = "dev_booking_pw"


def load_settings() -> Settings:
    env = os.environ
    return Settings(
        jwt_secret=env.get("JWT_SECRET", Settings.jwt_secret),
        kafka_bootstrap=env.get("KAFKA_BOOTSTRAP", Settings.kafka_bootstrap),
        property_service_url=env.get("PROPERTY_SERVICE_URL", Settings.property_service_url),
        review_service_url=env.get("REVIEW_URL", Settings.review_service_url),
        worker_group=env.get("BOOKING_WORKER_GROUP", Settings.worker_group),
        session_timeout_ms=int(env.get("BOOKING_SESSION_TIMEOUT_MS", Settings.session_timeout_ms)),
        mysql_host=env.get("MYSQL_HOST", Settings.mysql_host),
        mysql_port=int(env.get("MYSQL_PORT", Settings.mysql_port)),
        mysql_password=env.get("BOOKING_DB_PASSWORD", Settings.mysql_password),
    )
