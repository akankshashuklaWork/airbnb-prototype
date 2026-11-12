"""Dead-letter records (docs/kafka-event-contracts.md §6). A DLQ message is itself a valid envelope."""
from __future__ import annotations

import json
import re
import uuid
from typing import Any

from event_contracts import dlq_topic, make_envelope

_TRACE_RE = re.compile(r"^trace-[A-Za-z0-9-]{8,64}$")
_MAX_REASON = 2000
_MAX_ORIGINAL = 20000


def _as_text(raw: bytes | bytearray | str | None) -> str:
    if raw is None:
        return ""
    if isinstance(raw, (bytes, bytearray)):
        return bytes(raw).decode("utf-8", errors="replace")
    return raw


def extract_trace_id(original_text: str) -> str:
    """Keep the original trace_id when it can be read, so the failure stays attached to its journey (R-10.4)."""
    try:
        obj = json.loads(original_text)
        candidate = obj.get("trace_id") if isinstance(obj, dict) else None
        if isinstance(candidate, str) and _TRACE_RE.match(candidate):
            return candidate
    except ValueError:
        pass
    return f"trace-unknown-{uuid.uuid4()}"


def build_dlq_envelope(
    *,
    source_topic: str,
    partition: int,
    offset: int,
    consumer_group: str,
    attempts: int,
    failure_class: str,  # "PERMANENT" | "TRANSIENT_EXHAUSTED"
    failure_reason: str,
    raw_value: bytes | bytearray | str | None,
    actor_id: str,
) -> dict[str, Any]:
    original = _as_text(raw_value)
    payload = {
        "source_topic": source_topic,
        "source_partition": partition,
        "source_offset": offset,
        "consumer_group": consumer_group,
        "attempts": max(1, attempts),
        "failure_class": failure_class,
        "failure_reason": (failure_reason or "unknown failure")[:_MAX_REASON],
        "original_message": original[:_MAX_ORIGINAL],
    }
    return make_envelope(
        dlq_topic(source_topic),
        "dead_letter",
        f"{source_topic}-{partition}-{offset}",
        payload,
        actor_id=actor_id,
        idempotency_key=f"dlq-{source_topic}-{partition}-{offset}",
        trace_id=extract_trace_id(original),
    )
