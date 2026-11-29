"""property-worker: the `property-cache-invalidator` consumer group (US-15 part 2, ADR-006 "Failure modes").

property-service bumps the search-cache namespace itself right after each commit. If that INCR is lost (the service
crashed between the commit and the INCR, or Redis blipped), entries from before the change could be served until their
60 s TTL. This worker closes that gap: every property.updated / availability.updated event that the outbox relay
publishes bumps the same namespaces again. A repeated INCR is harmless (one extra cache miss), so duplicates need no
idempotency table.

    PYTHONPATH=shared/event-contracts/src:shared/platform/src .venv/bin/python workers/property-worker/cache_invalidator.py

Env: REDIS_URL (redis://127.0.0.1:6380/0), REDIS_TIMEOUT_SECONDS (0.5 here: a worker can wait longer than a search),
KAFKA_BOOTSTRAP (localhost:9092). Redis down: the event is retried, then dead-lettered to <topic>.dlq, never dropped.
"""
from __future__ import annotations

import importlib.util
import logging
import os
import signal
from collections.abc import Callable
from pathlib import Path
from typing import Any

from platform_kit import (
    ConsumerRunner,
    InMemoryIdempotencyStore,
    MessageProcessor,
    StepLogger,
    TransientError,
    ValidatingProducer,
)

GROUP = "property-cache-invalidator"
SERVICE = "property-worker"
TOPICS = ["property.updated", "availability.updated"]
log = logging.getLogger(SERVICE)

# Same key scheme as property-service, so both always bump the same namespaces (one copy of city_slot, not two).
_CACHE_FILE = Path(__file__).resolve().parents[2] / "services" / "property-service" / "app" / "cache.py"
_spec = importlib.util.spec_from_file_location("property_search_cache", _CACHE_FILE)
search_cache = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(search_cache)


def cities_of(envelope: dict[str, Any]) -> list[str]:
    """The listing's city, plus its old city when this update moved it (both caches hold it)."""
    payload = envelope["payload"]
    cities = [payload["city"]]
    old_city = (payload.get("old") or {}).get("city")
    if old_city:
        cities.append(old_city)
    return cities


def build_processor(cache: Any, dlq_publisher: Callable[[str, dict[str, Any]], None], *, group: str = GROUP,
                    step_logger: StepLogger | None = None, sleep: Callable[[float], None] | None = None) -> MessageProcessor:
    def handle(envelope: dict[str, Any], _msg: Any) -> None:
        if not cache.invalidate(*cities_of(envelope)):
            raise TransientError("redis unavailable: namespace not bumped")  # retried, then <topic>.dlq

    extra = {"sleep": sleep} if sleep else {}
    return MessageProcessor(group_id=group, service_name=SERVICE, handler=handle, dedupe=InMemoryIdempotencyStore(),
                            dlq_publisher=dlq_publisher, step_logger=step_logger, **extra)


def main() -> None:
    stopping = False

    def stop(*_: Any) -> None:
        nonlocal stopping
        stopping = True

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, stop)
    env = os.environ
    client = search_cache.connect_redis(env.get("REDIS_URL", "redis://127.0.0.1:6380/0"),
                                        float(env.get("REDIS_TIMEOUT_SECONDS", "0.5")))
    if client is None:
        log.warning("no Redis configured: nothing to invalidate, events are only consumed")
    bootstrap = env.get("KAFKA_BOOTSTRAP", "localhost:9092")
    producer = ValidatingProducer(bootstrap, SERVICE)  # only for <topic>.dlq records
    processor = build_processor(search_cache.SearchCache(client),
                                lambda topic, envelope: producer.publish(topic, envelope, flush=True))
    runner = ConsumerRunner(bootstrap, GROUP, TOPICS, processor)
    try:
        runner.run(lambda: stopping)
    finally:
        runner.close()


if __name__ == "__main__":
    main()
