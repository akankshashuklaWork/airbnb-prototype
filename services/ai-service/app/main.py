"""ai-service (port 8007: AI request intake and task status). Run from this folder:

    PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src \
      ../../.venv/bin/uvicorn app.main:create_ai_app --factory --port 8007 --reload

A factory (not a module-level `app`) so that importing this module never opens a Kafka or Mongo connection.
"""
from __future__ import annotations

from api_contract import create_app
from fastapi import FastAPI
from platform_kit.steplog import Sink, StepLogger

from .agents.risk import RiskDataReader as DebateDataReader
from .agents.risk_access import MongoRiskDataReader
from .api import approvals as approvals_api
from .api import learning as learning_api
from .api import results, stream, tasks
from .api import why_not as why_not_api
from .clients.properties import HttpPropertyLookup, PropertyLookup
from .config import Settings, load_settings
from .domain.approvals import ApprovalService
from .domain.requests import RequestService
from .events.publisher import EventPublisher, KafkaEventPublisher
from .store.approvals import ApprovalStore, MongoApprovalStore
from .store.learning import LearningStore, MongoLearningStore
from .store.tasks import MongoTaskStore, TaskStore


def create_ai_app(
    publisher: EventPublisher | None = None,
    settings: Settings | None = None,
    store: TaskStore | None = None,
    step_sink: Sink | None = None,
    approvals: ApprovalStore | None = None,
    learning: LearningStore | None = None,
    debate_data: DebateDataReader | None = None,
    property_lookup: PropertyLookup | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    if publisher is None:
        from platform_kit.producer import ValidatingProducer

        publisher = KafkaEventPublisher(ValidatingProducer(settings.kafka_bootstrap, "ai-service"))
    if store is None:
        store = MongoTaskStore.connect(settings)
        approvals = approvals or MongoApprovalStore(store.tasks.database)
        learning = learning or MongoLearningStore(store.tasks.database)
        debate_data = debate_data or MongoRiskDataReader(store.tasks.database)
        property_lookup = property_lookup or HttpPropertyLookup(settings.property_service_url, settings.jwt_secret)
        try:
            store.ensure_indexes()
            approvals.ensure_indexes()
            learning.ensure_indexes()
        except Exception:  # Mongo not up yet: the first request will say so (503); indexes are retried at next start
            pass
    app = create_app("ai-service", readiness_checks={})
    app.state.settings, app.state.tasks, app.state.learning = settings, store, learning
    app.state.debate_data, app.state.property_lookup = debate_data, property_lookup
    app.state.requests = RequestService(publisher, store, StepLogger("ai-service", step_sink),
                                        fault_injection=settings.fault_injection)
    steps = StepLogger("ai-service", step_sink)
    app.state.approvals = ApprovalService(publisher, store, approvals, steps)
    app.include_router(tasks.router)
    app.include_router(approvals_api.router)
    app.include_router(results.router)
    app.include_router(stream.router)
    app.include_router(learning_api.router)
    app.include_router(why_not_api.router)
    return app
