"""analytics-service (port 8006, owner M1: ingest and trace view). Run from this folder:

    PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src \
      ../../.venv/bin/uvicorn app.main:create_analytics_app --factory --port 8006 --reload

A factory (not a module-level `app`) so that importing this module never opens a Kafka connection.
"""
from __future__ import annotations

from api_contract import create_app
from fastapi import FastAPI
from platform_kit.steplog import Sink, StepLogger

from .api import events
from .config import Settings, load_settings
from .domain.ingest import IngestService
from .events.publisher import EventPublisher, KafkaEventPublisher


def create_analytics_app(
    publisher: EventPublisher | None = None, settings: Settings | None = None, step_sink: Sink | None = None
) -> FastAPI:
    settings = settings or load_settings()
    if publisher is None:
        from platform_kit.producer import ValidatingProducer

        publisher = KafkaEventPublisher(ValidatingProducer(settings.kafka_bootstrap, "analytics-service"))
    app = create_app("analytics-service", readiness_checks={})
    app.state.settings = settings
    app.state.ingest = IngestService(publisher, StepLogger("analytics-service", step_sink))
    app.include_router(events.router)
    return app
