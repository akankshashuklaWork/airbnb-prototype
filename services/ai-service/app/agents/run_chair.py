from __future__ import annotations

import signal
import threading
from datetime import UTC, datetime

from api_contract import ApiError
from platform_kit import (
    ConsumerRunner,
    InMemoryIdempotencyStore,
    MessageProcessor,
    TransientError,
    ValidatingProducer,
)
from platform_kit.steplog import StepLogger
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from ..clients.availability import HttpAvailabilityVerifier
from ..config import load_settings
from ..events.publisher import KafkaEventPublisher
from ..harness.plan_store import MongoPlanStore
from ..harness.run import MongoLookup
from ..harness.runner import AgentRunner
from .chair import ChairAgent
from .chair_store import MongoChairStore
from .evidence import MongoDebateEvidenceReader
from .pool_access import MongoPoolReader

GROUP = "agent-chair"
TOPICS = ["ai.requests", "debate.round.0", "debate.round.2"]


def main() -> None:
    settings = load_settings()
    client = MongoClient(
        settings.mongo_url,
        serverSelectionTimeoutMS=settings.mongo_timeout_ms,
        tz_aware=True,
    )
    database = client[settings.mongo_db]
    store = MongoChairStore(database)
    store.ensure_indexes()
    plans = MongoPlanStore(database)
    plans.ensure_indexes()
    chair = ChairAgent(
        store,
        plans,
        MongoPoolReader(database),
        HttpAvailabilityVerifier(settings.property_service_url, settings.jwt_secret),
        MongoDebateEvidenceReader(database),
    )
    producer = ValidatingProducer(settings.kafka_bootstrap, GROUP)
    steps = StepLogger(GROUP)
    runner = AgentRunner(
        chair,
        MongoLookup(database),
        KafkaEventPublisher(producer),
        steps,
        deadline_s=settings.task_timeout_s,
        fault_injection=settings.fault_injection,
    )
    processor = MessageProcessor(
        group_id=GROUP,
        service_name=GROUP,
        handler=runner.handle,
        dedupe=InMemoryIdempotencyStore(),
        dlq_publisher=lambda topic, envelope: producer.publish(topic, envelope, flush=True),
        step_logger=steps,
    )
    consumer = ConsumerRunner(settings.kafka_bootstrap, GROUP, TOPICS, processor, poll_timeout=0.25)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())

    def sweep_deadlines() -> None:
        while not stop.is_set():
            try:
                for task, outputs in chair.sweep():
                    runner.publish_for_task(task, outputs)
            except (ApiError, TransientError, PyMongoError) as exc:
                steps.log(
                    trace_id=None,
                    event_type="chair.deadline",
                    status="RETRY",
                    error=f"{type(exc).__name__}: {exc}",
                )
            stop.wait(0.25)

    sweeper = threading.Thread(target=sweep_deadlines, name="chair-deadlines", daemon=True)
    sweeper.start()
    try:
        consumer.run(stop.is_set)
    finally:
        stop.set()
        sweeper.join(timeout=5)
        consumer.close()
        client.close()
        print(dict(processor.stats), datetime.now(UTC).isoformat(), flush=True)


if __name__ == "__main__":
    main()
