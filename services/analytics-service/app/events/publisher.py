"""Publishes validated events to Kafka. ValidatingProducer re-validates every envelope BEFORE it is sent (R-6.13)."""
from __future__ import annotations

from typing import Any, Protocol

from api_contract import ApiError, ErrorCode
from platform_kit.producer import ValidatingProducer


class EventPublisher(Protocol):
    def publish(self, topic: str, envelope: dict[str, Any]) -> None:
        """Send the event or raise ApiError 503 EVENT_BUS_UNAVAILABLE (the caller should retry)."""


class KafkaEventPublisher:
    def __init__(self, producer: ValidatingProducer, flush_timeout: float = 2.0) -> None:
        self._producer = producer
        self._flush_timeout = flush_timeout

    def publish(self, topic: str, envelope: dict[str, Any]) -> None:
        try:
            self._producer.publish(topic, envelope)
            self._producer.flush(self._flush_timeout)
        except Exception as exc:  # the broker is down or slow: nothing is confirmed, so tell the client
            message = "Event bus unavailable; the event was not sent"
            raise ApiError.unavailable(ErrorCode.EVENT_BUS_UNAVAILABLE, message) from exc
