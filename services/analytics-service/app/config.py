"""Settings for analytics-service (port 8006). Defaults match docker-compose; override with environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    jwt_secret: str = "change-me-dev-only"  # must equal user-service's JWT_SECRET (tokens are verified, never issued, here)
    kafka_bootstrap: str = "127.0.0.1:9092"


def load_settings() -> Settings:
    d = Settings()
    return Settings(
        jwt_secret=os.getenv("JWT_SECRET", d.jwt_secret),
        kafka_bootstrap=os.getenv("KAFKA_BOOTSTRAP", d.kafka_bootstrap),
    )
