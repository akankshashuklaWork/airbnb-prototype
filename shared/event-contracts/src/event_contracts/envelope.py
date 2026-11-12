"""Envelope construction and validation (professor requirements R-6.12, R-6.13, R-6.14).

`validate_envelope` is called by producers BEFORE publishing and by consumers AFTER consuming. If it raises
EnvelopeError, the message is never processed: consumers send it to the dead-letter topic.
"""
from __future__ import annotations

import json
import uuid
from datetime import UTC, date, datetime
from typing import Any

from jsonschema import Draft202012Validator

from .registry import CONTRACT_DIR, Registry, get_registry
from .rules import RULES

_ENVELOPE_SCHEMA = json.loads((CONTRACT_DIR / "envelope.schema.json").read_text(encoding="utf-8"))
Draft202012Validator.check_schema(_ENVELOPE_SCHEMA)
_ENVELOPE_VALIDATOR = Draft202012Validator(_ENVELOPE_SCHEMA)

# Error codes (stored in the DLQ `failure_reason`; counted as "rejected envelopes" on the Platform dashboard)
ENVELOPE_NOT_JSON = "ENVELOPE_NOT_JSON"
ENVELOPE_NOT_OBJECT = "ENVELOPE_NOT_OBJECT"
ENVELOPE_SCHEMA = "ENVELOPE_SCHEMA"
ENVELOPE_TIMESTAMP = "ENVELOPE_TIMESTAMP"
ENVELOPE_UNKNOWN_TOPIC = "ENVELOPE_UNKNOWN_TOPIC"
ENVELOPE_TOPIC_MISMATCH = "ENVELOPE_TOPIC_MISMATCH"
ENVELOPE_UNKNOWN_EVENT_TYPE = "ENVELOPE_UNKNOWN_EVENT_TYPE"
PAYLOAD_INVALID = "PAYLOAD_INVALID"
PAYLOAD_RULE = "PAYLOAD_RULE"


class EnvelopeError(Exception):
    """A message violates the shared envelope or its payload contract."""

    def __init__(self, code: str, message: str, details: list[str] | None = None):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.details = details or []


def new_trace_id() -> str:
    return f"trace-{uuid.uuid4()}"


def utc_now_iso() -> str:
    now = datetime.now(UTC)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


def make_envelope(
    event_type: str,
    entity_type: str,
    entity_id: str,
    payload: dict[str, Any],
    *,
    actor_id: str,
    idempotency_key: str,
    trace_id: str | None = None,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Build an envelope. Reuse the incoming `trace_id` for anything you emit while handling another event."""
    return {
        "event_type": event_type,
        "trace_id": trace_id or new_trace_id(),
        "timestamp": timestamp or utc_now_iso(),
        "actor_id": actor_id,
        "entity": {"entity_type": entity_type, "entity_id": entity_id},
        "payload": payload,
        "idempotency_key": idempotency_key,
    }


def _reject_constant(name: str) -> Any:
    raise ValueError(f"non-standard JSON constant {name}")


def _parse(raw: bytes | bytearray | str | dict[str, Any] | None) -> dict[str, Any]:
    if raw is None:
        raise EnvelopeError(ENVELOPE_NOT_JSON, "empty message value")
    if isinstance(raw, dict):
        return raw
    try:
        text = raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else raw
        obj = json.loads(text, parse_constant=_reject_constant)
    except (UnicodeDecodeError, ValueError) as exc:
        raise EnvelopeError(ENVELOPE_NOT_JSON, f"message is not valid JSON ({exc})") from exc
    if not isinstance(obj, dict):
        raise EnvelopeError(ENVELOPE_NOT_OBJECT, f"envelope must be a JSON object, got {type(obj).__name__}")
    return obj


def _fmt(error: Any) -> str:
    path = "/".join(str(p) for p in error.absolute_path) or "(root)"
    return f"{path}: {error.message}"


def validate_envelope(
    raw: bytes | bytearray | str | dict[str, Any] | None,
    topic: str,
    *,
    registry: Registry | None = None,
) -> dict[str, Any]:
    """Validate a message against the shared envelope, the topic rule, and the per-event payload schema.

    Returns the parsed envelope dict, or raises EnvelopeError with a stable `code`.
    """
    reg = registry or get_registry()
    obj = _parse(raw)

    errors = sorted(_ENVELOPE_VALIDATOR.iter_errors(obj), key=lambda e: [str(p) for p in e.absolute_path])
    if errors:
        details = [_fmt(e) for e in errors]
        raise EnvelopeError(ENVELOPE_SCHEMA, "; ".join(details)[:500], details)

    try:
        datetime.fromisoformat(obj["timestamp"].replace("Z", "+00:00"))
    except ValueError as exc:
        raise EnvelopeError(ENVELOPE_TIMESTAMP, f"timestamp is not a real date/time: {obj['timestamp']}") from exc

    event_type: str = obj["event_type"]
    if reg.is_dlq_topic(topic):
        source = topic[: -len(".dlq")]
        if source not in reg.topics:
            raise EnvelopeError(ENVELOPE_UNKNOWN_TOPIC, f"unknown dead-letter topic {topic!r}")
        if event_type != topic:
            raise EnvelopeError(ENVELOPE_TOPIC_MISMATCH, f"event_type {event_type!r} must equal DLQ topic {topic!r}")
        validator = reg.dlq_validator
    else:
        if topic not in reg.topics:
            raise EnvelopeError(ENVELOPE_UNKNOWN_TOPIC, f"unknown topic {topic!r}")
        if not (event_type == topic or event_type.startswith(topic + ".")):
            raise EnvelopeError(ENVELOPE_TOPIC_MISMATCH, f"event_type {event_type!r} does not belong to topic {topic!r}")
        found = reg.payload_validators.get(event_type)
        if found is None:
            raise EnvelopeError(ENVELOPE_UNKNOWN_EVENT_TYPE, f"no payload schema registered for {event_type!r}")
        validator = found

    payload_errors = sorted(validator.iter_errors(obj["payload"]), key=lambda e: [str(p) for p in e.absolute_path])
    if payload_errors:
        details = [f"payload/{_fmt(e)}" for e in payload_errors]
        raise EnvelopeError(PAYLOAD_INVALID, "; ".join(details)[:500], details)

    for field in reg.date_fields.get(event_type, ()):
        value = obj["payload"].get(field)
        if value is not None:
            try:
                date.fromisoformat(value)
            except ValueError as exc:
                raise EnvelopeError(PAYLOAD_INVALID, f"payload.{field} is not a real calendar date: {value}") from exc

    for rule in RULES.get(event_type, []):
        problem = rule(obj["payload"])
        if problem:
            raise EnvelopeError(PAYLOAD_RULE, problem)

    return obj


def message_key(topic: str, envelope: dict[str, Any], registry: Registry | None = None) -> str:
    """Kafka message key for an envelope, per topics.yaml (ordering + isolation, ADR-005)."""
    reg = registry or get_registry()
    spec = reg.topics.get(topic)
    if spec is None:  # e.g. a DLQ topic
        return envelope["entity"]["entity_id"]
    if spec.key == "trace_id":
        return envelope["trace_id"]
    if spec.key.startswith("payload."):
        value = envelope["payload"].get(spec.key.split(".", 1)[1])
        if value:
            return str(value)
    return envelope["entity"]["entity_id"]


__all__ = [
    "EnvelopeError", "validate_envelope", "make_envelope", "message_key", "new_trace_id", "utc_now_iso",
    "ENVELOPE_NOT_JSON", "ENVELOPE_NOT_OBJECT", "ENVELOPE_SCHEMA", "ENVELOPE_TIMESTAMP", "ENVELOPE_UNKNOWN_TOPIC",
    "ENVELOPE_TOPIC_MISMATCH", "ENVELOPE_UNKNOWN_EVENT_TYPE", "PAYLOAD_INVALID", "PAYLOAD_RULE",
]
