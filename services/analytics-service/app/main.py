"""analytics-service (port 8006, owner M1: ingest and trace view). Run from this folder:

    PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src \
      ../../.venv/bin/uvicorn app.main:create_analytics_app --factory --port 8006 --reload

A factory (not a module-level `app`) so that importing this module never opens a Kafka connection.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime

from api_contract import create_app
from fastapi import FastAPI
from platform_kit.steplog import Sink, StepLogger

from .api import ai, dashboards, events, market, platform, trace
from .clients.properties import PropertyDirectory
from .clients.snapshots import SnapshotClient
from .config import Settings, load_settings
from .domain.ingest import IngestService
from .events.kafka_stats import ConfluentKafkaStats, KafkaStats
from .events.publisher import EventPublisher, KafkaEventPublisher
from .store.mongo import MongoStore, TraceStore


def create_analytics_app(
    publisher: EventPublisher | None = None,
    settings: Settings | None = None,
    step_sink: Sink | None = None,
    store: TraceStore | None = None,
    kafka_stats: KafkaStats | None = None,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    snapshots: SnapshotClient | None = None,
    properties: PropertyDirectory | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    if publisher is None:
        from platform_kit.producer import ValidatingProducer

        publisher = KafkaEventPublisher(ValidatingProducer(settings.kafka_bootstrap, "analytics-service"))
    store = store or MongoStore.connect(settings)
    step_sink = step_sink or store.write_step
    app = create_app("analytics-service", readiness_checks={})
    app.state.settings = settings
    app.state.store = store
    app.state.kafka_stats = kafka_stats or ConfluentKafkaStats(settings.kafka_bootstrap)
    app.state.clock = clock
    app.state.snapshots = snapshots or SnapshotClient(settings)
    app.state.properties = properties or PropertyDirectory(settings)
    app.state.ingest = IngestService(publisher, StepLogger("analytics-service", step_sink))
    app.include_router(events.router)
    app.include_router(trace.router)
    app.include_router(platform.router)
    app.include_router(ai.router)
    app.include_router(dashboards.router)
    app.include_router(market.router)
    return app
