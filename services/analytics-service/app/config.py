"""Settings for analytics-service (port 8006). Defaults match docker-compose; override with environment variables."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    kafka_bootstrap: str = "127.0.0.1:9092"


def load_settings() -> Settings:
    return Settings(kafka_bootstrap=os.getenv("KAFKA_BOOTSTRAP", Settings.kafka_bootstrap))
