"""Producer that validates every envelope BEFORE it reaches Kafka (R-6.13) and always sets the ordering key (ADR-005)."""
from __future__ import annotations

import json
from typing import Any

from event_contracts import Registry, get_registry, message_key, validate_envelope

from .errors import PublishError


class ValidatingProducer:
    def __init__(
        self,
        bootstrap_servers: str,
        source_service: str,
        *,
        producer: Any | None = None,  # injectable for tests
        registry: Registry | None = None,
        extra_config: dict[str, Any] | None = None,
    ):
        self._source_service = source_service
        self._registry = registry or get_registry()
        self._errors: list[str] = []
        if producer is None:
            from confluent_kafka import Producer  # imported lazily so unit tests don't need the C library

            config: dict[str, Any] = {
                "bootstrap.servers": bootstrap_servers,
                "client.id": source_service,
                "enable.idempotence": True,  # broker-side de-duplication of producer retries
                "acks": "all",
                "linger.ms": 5,
            }
            config.update(extra_config or {})
            producer = Producer(config)
        self._producer = producer

    def publish(self, topic: str, envelope: dict[str, Any], *, key: str | None = None, flush: bool = False) -> None:
        """Validate then send. Invalid envelopes raise EnvelopeError and NOTHING is sent."""
        validate_envelope(envelope, topic, registry=self._registry)
        msg_key = key or message_key(topic, envelope, self._registry)
        self._producer.produce(
            topic,
            value=json.dumps(envelope, separators=(",", ":")).encode("utf-8"),
            key=msg_key.encode("utf-8"),
            headers=[("schema_version", b"1"), ("source_service", self._source_service.encode("utf-8"))],
            on_delivery=self._on_delivery,
        )
        self._producer.poll(0)
        if flush:
            self.flush()

    def _on_delivery(self, err: Any, msg: Any) -> None:
        if err is not None:
            self._errors.append(str(err))

    def flush(self, timeout: float = 10.0) -> None:
        remaining = self._producer.flush(timeout)
        if remaining or self._errors:
            problems, self._errors = self._errors, []
            raise PublishError(f"{remaining} message(s) undelivered; delivery errors: {problems}")
