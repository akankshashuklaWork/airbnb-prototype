"""The consumer-side failure contract in one place (docs/kafka-event-contracts.md §9, ADR-004, ADR-014).

    validate envelope  ->  dedupe  ->  handle (bounded retry)  ->  record idempotency  ->  (caller commits the offset)

Anything that cannot be handled ends up in `<topic>.dlq`, never silently dropped and never half-processed. The caller
commits the Kafka offset ONLY after `process()` returns, i.e. after success OR after the DLQ publish succeeded.
"""
from __future__ import annotations

import random
import time
from collections import Counter
from collections.abc import Callable
from typing import Any

from event_contracts import EnvelopeError, Registry, dlq_topic, get_registry, validate_envelope

from .dlq import build_dlq_envelope
from .errors import PermanentError
from .idempotency import IdempotencyStore
from .retry import DEFAULT_BACKOFF, DEFAULT_JITTER, DEFAULT_MAX_ATTEMPTS, compute_backoff
from .steplog import StepLogger

Handler = Callable[[dict[str, Any], Any], None]
DlqPublisher = Callable[[str, dict[str, Any]], None]  # (dlq_topic, envelope) -> None; must be durable or raise


class Outcome:
    PROCESSED = "PROCESSED"
    DUPLICATE_SKIPPED = "DUPLICATE_SKIPPED"
    DLQ = "DLQ"


class MessageProcessor:
    def __init__(
        self,
        *,
        group_id: str,
        service_name: str,
        handler: Handler,
        dedupe: IdempotencyStore,
        dlq_publisher: DlqPublisher,
        step_logger: StepLogger | None = None,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
        backoff: tuple[float, ...] = DEFAULT_BACKOFF,
        jitter: float = DEFAULT_JITTER,
        sleep: Callable[[float], None] = time.sleep,
        rng: Callable[[], float] = random.random,
        record_after_success: bool = True,
        registry: Registry | None = None,
    ):
        self.group_id = group_id
        self.service_name = service_name
        self.handler = handler
        self.dedupe = dedupe
        self.dlq_publisher = dlq_publisher
        self.steps = step_logger or StepLogger(service_name)
        self.max_attempts = max_attempts
        self.backoff = backoff
        self.jitter = jitter
        self.sleep = sleep
        self.rng = rng
        self.record_after_success = record_after_success
        self.registry = registry or get_registry()
        self.stats: Counter[str] = Counter()

    # ------------------------------------------------------------------ public
    def process(self, msg: Any) -> str:
        """Handle one Kafka message (duck-typed: topic(), partition(), offset(), value())."""
        topic = msg.topic()
        started = time.perf_counter()

        try:
            envelope = validate_envelope(msg.value(), topic, registry=self.registry)
        except EnvelopeError as exc:
            self._dead_letter(msg, "PERMANENT", f"{exc.code}: {exc.message}", attempts=1)
            self.stats["REJECTED_ENVELOPE"] += 1
            self.steps.log(
                trace_id=None, event_type=topic, status="REJECTED_ENVELOPE", error=exc.code,
                latency_ms=(time.perf_counter() - started) * 1000,
            )
            return Outcome.DLQ

        trace_id, key = envelope["trace_id"], envelope["idempotency_key"]

        if self.dedupe.is_done(self.group_id, key):
            self.stats[Outcome.DUPLICATE_SKIPPED] += 1
            self.steps.log(
                trace_id=trace_id, event_type=envelope["event_type"], status="DUPLICATE_SKIPPED",
                latency_ms=(time.perf_counter() - started) * 1000, idempotency_key=key,
            )
            return Outcome.DUPLICATE_SKIPPED

        attempts = 0
        while True:
            attempts += 1
            try:
                self.handler(envelope, msg)
                break
            except PermanentError as exc:
                self._dead_letter(msg, "PERMANENT", f"{type(exc).__name__}: {exc}", attempts)
                self.steps.log(
                    trace_id=trace_id, event_type=envelope["event_type"], status="DLQ_PERMANENT", error=str(exc),
                    latency_ms=(time.perf_counter() - started) * 1000, attempts=attempts,
                )
                return Outcome.DLQ
            except Exception as exc:  # TransientError and unexpected errors are both retried (bounded)
                self.steps.log(
                    trace_id=trace_id, event_type=envelope["event_type"], status="ATTEMPT_FAILED",
                    error=f"{type(exc).__name__}: {exc}", attempt=attempts,
                )
                if attempts < self.max_attempts:
                    self.stats["RETRY"] += 1  # a retry really will happen (what the Platform dashboard counts)
                if attempts >= self.max_attempts:
                    self._dead_letter(msg, "TRANSIENT_EXHAUSTED", f"{type(exc).__name__}: {exc}", attempts)
                    self.steps.log(
                        trace_id=trace_id, event_type=envelope["event_type"], status="DLQ_TRANSIENT_EXHAUSTED",
                        error=str(exc), latency_ms=(time.perf_counter() - started) * 1000, attempts=attempts,
                    )
                    return Outcome.DLQ
                self.sleep(compute_backoff(attempts, self.backoff, self.jitter, self.rng))

        if self.record_after_success:
            self.dedupe.mark_done(self.group_id, key, trace_id)
        self.stats[Outcome.PROCESSED] += 1
        self.steps.log(
            trace_id=trace_id, event_type=envelope["event_type"], status="PROCESSED",
            latency_ms=(time.perf_counter() - started) * 1000, attempts=attempts, idempotency_key=key,
        )
        return Outcome.PROCESSED

    # ----------------------------------------------------------------- private
    def _dead_letter(self, msg: Any, failure_class: str, reason: str, attempts: int) -> None:
        topic = msg.topic()
        record = build_dlq_envelope(
            source_topic=topic,
            partition=msg.partition(),
            offset=msg.offset(),
            consumer_group=self.group_id,
            attempts=attempts,
            failure_class=failure_class,
            failure_reason=reason,
            raw_value=msg.value(),
            actor_id=f"svc-{self.service_name}",
        )
        self.dlq_publisher(dlq_topic(topic), record)  # raises if the DLQ write fails -> caller must NOT commit the offset
        self.stats["DLQ"] += 1
