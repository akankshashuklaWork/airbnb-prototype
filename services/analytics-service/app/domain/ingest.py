"""Rules for POST /events/ingest. No HTTP and no Kafka client here: easy to unit-test.

Two modes (api-specification 7): client mode builds the envelope here; envelope mode validates a ready-made one.
Every input is validated BEFORE anything is published. A rejected input is never sent and is counted as a
rejected envelope in the step log (REQ-ANL-02); every step writes the 7 step-log fields (REQ-OBS-01).
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from api_contract import ApiError, ErrorCode
from event_contracts import EnvelopeError, Registry, get_registry, make_envelope, validate_envelope
from platform_kit.steplog import StepLogger

from ..events.publisher import EventPublisher
from ..models.ingest import IngestRequest
from .security import Caller

CLIENT_EVENT_TYPES = frozenset({"property.viewed"})  # what any visitor may send; other types need a service token
ANONYMOUS = "guest-anonymous"
NOT_ALLOWED = "EVENT_TYPE_NOT_ALLOWED"
_ANON = Caller(sub=ANONYMOUS, role="guest")  # stands in for "no token" when the sensitive-type rule is checked


@dataclass(frozen=True)
class _Ctx:
    """What one call knows about itself, for the step log."""

    trace_id: str
    event_type: str  # as the caller named it ("unknown" if they did not)
    started: float


class IngestService:
    def __init__(
        self,
        publisher: EventPublisher,
        steps: StepLogger,
        registry: Registry | None = None,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.publisher = publisher
        self.steps = steps
        self.registry = registry or get_registry()
        self.now = now  # injectable so tests can pin the minute bucket

    def ingest(self, caller: Caller | None, request: IngestRequest, trace_id: str) -> tuple[str, str]:
        """Returns (topic, trace_id) of the published event."""
        started = time.perf_counter()
        if request.envelope is not None:
            return self._envelope_mode(caller, request.envelope, trace_id, started)
        return self._client_mode(caller, request, trace_id, started)

    # ------------------------------------------------------------------ client mode
    def _client_mode(self, caller: Caller | None, request: IngestRequest, trace_id: str, started: float) -> tuple[str, str]:
        event_type = str(request.event_type)
        ctx = _Ctx(trace_id, event_type, started)
        if event_type not in CLIENT_EVENT_TYPES:
            self._reject(ctx, EnvelopeError(NOT_ALLOWED, f"{event_type!r} cannot be sent by clients"))
        payload = dict(request.payload or {})
        payload.pop("viewer_id", None)  # never trust a client-supplied identity: it comes from the token or is absent
        if caller is not None:
            payload["viewer_id"] = caller.sub
        pid = payload["property_id"] if isinstance(payload.get("property_id"), str) else "unknown"
        minute = self.now().strftime("%Y%m%d%H%M")
        envelope = make_envelope(
            event_type, "property", pid, payload,
            actor_id=caller.sub if caller else ANONYMOUS,
            idempotency_key=f"view-{request.session_id}-{pid}-{minute}",  # same session + property + minute = one event
            trace_id=trace_id,
        )
        return self._validate_and_publish(ctx, envelope)

    # ------------------------------------------------------------------ envelope mode
    def _envelope_mode(
        self, caller: Caller | None, envelope: dict[str, Any], trace_id: str, started: float
    ) -> tuple[str, str]:
        raw_type, raw_trace = envelope.get("event_type"), envelope.get("trace_id")
        event_type = raw_type if isinstance(raw_type, str) else "unknown"
        ctx = _Ctx(raw_trace if isinstance(raw_trace, str) else trace_id, event_type, started)
        if not isinstance(raw_type, str):
            self._reject(ctx, EnvelopeError("ENVELOPE_SCHEMA", "event_type must be a string"))
        return self._validate_and_publish(ctx, envelope, restrict_to=caller or _ANON)

    # ------------------------------------------------------------------ shared
    def _topic(self, ctx: _Ctx) -> str:
        topic = self.registry.topic_for_event_type(ctx.event_type)
        if topic is None:
            self._reject(ctx, EnvelopeError("ENVELOPE_UNKNOWN_EVENT_TYPE", f"no topic for {ctx.event_type!r}"))
        return topic

    def _validate_and_publish(
        self, ctx: _Ctx, envelope: dict[str, Any], restrict_to: Caller | None = None
    ) -> tuple[str, str]:
        topic = self._topic(ctx)
        try:
            validate_envelope(envelope, topic, registry=self.registry)
        except EnvelopeError as exc:
            self._reject(ctx, exc)
        # A valid envelope of a sensitive type (booking.approved ...) may only come from a trusted service.
        # Validation comes first, so a malformed envelope is always a counted 422, whoever sends it.
        if restrict_to is not None and ctx.event_type not in CLIENT_EVENT_TYPES and restrict_to.role != "service":
            self._step(ctx, "FORBIDDEN", "service token required")
            raise ApiError.forbidden(f"Only services may publish {ctx.event_type!r} events")
        try:
            self.publisher.publish(topic, envelope)
        except ApiError as exc:
            self._step(ctx, "FAILED", exc.code)
            raise
        self._step(ctx, "PUBLISHED")
        return topic, ctx.trace_id

    def _reject(self, ctx: _Ctx, error: EnvelopeError):
        """Count it (a step-log row), never publish it, answer 422 with the reasons."""
        self._step(ctx, "REJECTED", error.code, event_type="envelope.rejected", rejected_event_type=ctx.event_type)
        details = {"code": error.code, "errors": error.details or [error.message]}
        raise ApiError.unprocessable(ErrorCode.ENVELOPE_INVALID, "The event is not valid and was not sent", details)

    def _step(self, ctx: _Ctx, status: str, error: str | None = None, event_type: str | None = None, **extra: Any) -> None:
        self.steps.log(
            trace_id=ctx.trace_id, event_type=event_type or ctx.event_type, status=status, error=error,
            latency_ms=(time.perf_counter() - ctx.started) * 1000, source="events/ingest", **extra,
        )
