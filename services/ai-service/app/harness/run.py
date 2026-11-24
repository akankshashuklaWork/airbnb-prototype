"""Run one agent process: Kafka -> MessageProcessor (dedupe, retry, dead letters) -> AgentRunner -> Kafka.

    run_agent(agent, topics, deadline_s=15)   # blocks until SIGINT/SIGTERM

Env: KAFKA_BOOTSTRAP, MONGO_URL, MONGO_DB, AI_FAULT_INJECTION. Each agent has its own consumer group `agent-<name>`.
"""
from __future__ import annotations

import signal
import threading
from typing import Any

from platform_kit import ConsumerRunner, InMemoryIdempotencyStore, MessageProcessor, ValidatingProducer
from platform_kit.steplog import StepLogger

from ..config import load_settings
from ..events.publisher import KafkaEventPublisher
from .runner import Agent, AgentRunner


class MongoLookup:
    def __init__(self, database):
        self.tasks, self.pools = database["ai_tasks"], database["property_pools"]

    def task_by_trace(self, trace_id: str) -> dict[str, Any] | None:
        return self.tasks.find_one({"trace_id": trace_id}, {"_id": 0})

    def pool_ids(self, pool_id: str) -> set[str]:
        pool = self.pools.find_one({"pool_id": pool_id}) or {}
        return {p["property_id"] for p in pool.get("properties", [])}


def run_agent(agent: Agent, topics: list[str], deadline_s: float) -> None:
    from pymongo import MongoClient

    settings, service = load_settings(), f"agent-{agent.name}"
    producer = ValidatingProducer(settings.kafka_bootstrap, service)
    lookup = MongoLookup(MongoClient(settings.mongo_url, tz_aware=True)[settings.mongo_db])
    runner = AgentRunner(agent, lookup, KafkaEventPublisher(producer), StepLogger(service), deadline_s=deadline_s,
                         fault_injection=settings.fault_injection)
    processor = MessageProcessor(group_id=service, service_name=service, handler=runner.handle,
                                 dedupe=InMemoryIdempotencyStore(),
                                 dlq_publisher=lambda topic, envelope: producer.publish(topic, envelope, flush=True))
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    consumer = ConsumerRunner(settings.kafka_bootstrap, service, topics, processor)
    try:
        consumer.run(stop.is_set)
    finally:
        consumer.close()
