"""Kafka consumer loop with MANUAL offset commits (ADR-004).

The offset is committed only after MessageProcessor.process() returns (message handled, duplicate skipped, or safely
dead-lettered). A crash anywhere before that point means Kafka redelivers the message — and idempotency makes that safe.
"""
from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

from .processor import MessageProcessor

log = logging.getLogger(__name__)


class ConsumerRunner:
    def __init__(
        self,
        bootstrap_servers: str,
        group_id: str,
        topics: list[str],
        processor: MessageProcessor,
        *,
        auto_offset_reset: str = "earliest",
        poll_timeout: float = 1.0,
        consumer: Any | None = None,  # injectable for tests
        extra_config: dict[str, Any] | None = None,  # e.g. session.timeout.ms: how fast a dead member is replaced
    ):
        self.processor = processor
        self._reset = auto_offset_reset
        self.poll_timeout = poll_timeout
        self._pending: list[Any] = []
        self._assigned = False
        self.commit_failures = 0
        if consumer is None:
            from confluent_kafka import Consumer  # lazy import (see producer.py)

            consumer = Consumer({
                "bootstrap.servers": bootstrap_servers,
                "group.id": group_id,
                "client.id": f"{group_id}-{id(self) % 10000}",
                "enable.auto.commit": False,          # we commit manually, after handling
                "auto.offset.reset": auto_offset_reset,
                "isolation.level": "read_committed",
                **(extra_config or {}),
            })
        self._consumer = consumer
        self._consumer.subscribe(topics, on_assign=self._on_assign)

    def _on_assign(self, consumer: Any, partitions: list[Any]) -> None:
        if self._reset == "latest":
            self._pin_to_end(consumer, partitions)
        self._assigned = True

    @staticmethod
    def _pin_to_end(consumer: Any, partitions: list[Any]) -> None:
        """Start a NEW group at the end of each partition, decided now, at assignment.

        With only `auto.offset.reset=latest` the consumer works out "the end" lazily, on its first fetch, which can come
        AFTER the caller has started producing: messages produced right after wait_for_assignment() were then silently
        skipped (seen on CI and reproduced locally: about 1 run in 8 lost everything). A group that already has a
        committed offset keeps it.
        """
        from confluent_kafka import OFFSET_INVALID

        for tp, committed in zip(partitions, consumer.committed(partitions, timeout=10), strict=True):
            if committed.offset == OFFSET_INVALID or committed.offset < 0:
                tp.offset = consumer.get_watermark_offsets(tp, timeout=10)[1]
        consumer.assign(partitions)

    def wait_for_assignment(self, timeout: float = 30.0) -> None:
        """Join the group and get partitions BEFORE producing test messages (with offset reset 'latest')."""
        deadline = time.monotonic() + timeout
        while not self._assigned:
            if time.monotonic() > deadline:
                raise TimeoutError("consumer did not receive a partition assignment in time")
            msg = self._consumer.poll(0.2)
            if msg is not None and not self._is_error(msg):
                self._pending.append(msg)

    @staticmethod
    def _is_error(msg: Any) -> bool:
        err = msg.error()
        if err is None:
            return False
        from confluent_kafka import KafkaError

        if err.code() == KafkaError._PARTITION_EOF:  # noqa: SLF001 - documented public constant
            return True
        raise RuntimeError(f"Kafka consumer error: {err}")

    def _next(self) -> Any | None:
        if self._pending:
            return self._pending.pop(0)
        msg = self._consumer.poll(self.poll_timeout)
        if msg is None or self._is_error(msg):
            return None
        return msg

    def run(self, should_stop: Callable[[], bool], max_messages: int | None = None) -> int:
        """Process messages until `should_stop()` is true or `max_messages` were handled. Returns the count."""
        handled = 0
        while not should_stop() and (max_messages is None or handled < max_messages):
            msg = self._next()
            if msg is None:
                continue
            self.processor.process(msg)                       # may raise if the DLQ write fails -> no commit
            self._commit(msg)
            handled += 1
        return handled

    def _commit(self, msg: Any) -> None:
        from confluent_kafka import KafkaException

        try:
            self._consumer.commit(message=msg, asynchronous=False)
        except KafkaException as exc:
            error = exc.args[0] if exc.args else None
            if error is None or not hasattr(error, "fatal") or error.fatal():
                raise
            self.commit_failures += 1
            log.warning("offset commit failed for %s[%s]@%s, continuing: %s",
                        msg.topic(), msg.partition(), msg.offset(), error)

    def committed_offsets(self) -> list[dict[str, int | str]]:
        """Committed offset per assigned partition (evidence for R-13.2)."""
        assignment = self._consumer.assignment()
        return [
            {"topic": tp.topic, "partition": tp.partition, "offset": tp.offset}
            for tp in self._consumer.committed(assignment, timeout=10)
        ]

    def close(self) -> None:
        self._consumer.close()
