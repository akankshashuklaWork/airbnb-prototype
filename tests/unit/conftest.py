"""Test doubles shared by the unit tests (no Kafka, no Docker needed)."""
from __future__ import annotations

from typing import Any

import pytest
from event_contracts import validate_envelope


class FakeMessage:
    """Looks like a confluent_kafka.Message for the parts the platform kit uses."""

    def __init__(self, topic: str, value: bytes | str | None, partition: int = 0, offset: int = 0, key: bytes | None = None):
        self._topic, self._value, self._partition, self._offset, self._key = topic, value, partition, offset, key

    def topic(self) -> str: return self._topic
    def partition(self) -> int: return self._partition
    def offset(self) -> int: return self._offset
    def key(self) -> bytes | None: return self._key
    def error(self) -> None: return None

    def value(self) -> bytes | str | None:
        if isinstance(self._value, str):
            return self._value.encode("utf-8")
        return self._value


class FakeDlq:
    """DLQ publisher that ALSO validates what it is given — a DLQ record must itself be a valid envelope."""

    def __init__(self, fail: bool = False):
        self.records: list[tuple[str, dict[str, Any]]] = []
        self.fail = fail

    def __call__(self, topic: str, envelope: dict[str, Any]) -> None:
        if self.fail:
            raise RuntimeError("DLQ broker unavailable")
        validate_envelope(envelope, topic)
        self.records.append((topic, envelope))


class FakeKafkaProducer:
    """Stands in for confluent_kafka.Producer."""

    def __init__(self) -> None:
        self.produced: list[dict[str, Any]] = []

    def produce(self, topic: str, value: bytes, key: bytes, headers: list[tuple[str, bytes]], on_delivery: Any) -> None:
        self.produced.append({"topic": topic, "value": value, "key": key, "headers": dict(headers)})

    def poll(self, timeout: float) -> int: return 0
    def flush(self, timeout: float = 0) -> int: return 0


@pytest.fixture
def dlq() -> FakeDlq:
    return FakeDlq()
