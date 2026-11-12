"""Generate a valid sample payload/envelope for any registered event type (used by tests, docs and demos)."""
from __future__ import annotations

from typing import Any

from .envelope import make_envelope
from .registry import _ENUM, _RANGE, Registry, get_registry  # noqa: PLC2701  (shared helpers, same package)

_START_DATES = {"check_in", "start_date"}
_END_DATES = {"check_out", "end_date"}
_ENTITY_FOR_PREFIX = {
    "booking": "reservation", "property": "property", "availability": "availability", "message": "message",
    "review": "review", "waitlist": "waitlist_entry", "ai": "ai_task", "debate": "ai_task",
}


def _sample_value(name: str, spec: str) -> Any:
    base = spec.strip().rstrip("?")
    if base == "str":
        return f"{name}-sample"
    if base == "bool":
        return True
    if base == "int":
        return 1
    if base == "num":
        return 1.5
    if base == "date":
        if name in _END_DATES:
            return "2026-12-04"
        return "2026-12-02"
    if base == "ts":
        return "2026-11-16T18:30:12.481Z"
    if base == "obj":
        return {}
    if base == "arr":
        return []
    if base == "arr[str]":
        return ["sample"]
    if (m := _RANGE.match(base)):
        kind, lo, hi = m.groups()
        cast = int if kind == "int" else float
        if lo is not None:
            return cast(lo)
        return cast(hi) if hi is not None else cast(1)
    if (m := _ENUM.match(base)):
        return m.group(1).split("|")[0]
    raise ValueError(f"cannot sample spec {spec!r}")


def sample_payload(event_type: str, registry: Registry | None = None) -> dict[str, Any]:
    """A minimal valid payload (required fields only)."""
    reg = registry or get_registry()
    fields = reg.payload_specs[event_type]
    return {name: _sample_value(name, spec) for name, spec in fields.items() if not spec.strip().endswith("?")}


def sample_envelope(event_type: str, registry: Registry | None = None, **overrides: Any) -> dict[str, Any]:
    reg = registry or get_registry()
    payload = overrides.pop("payload", None) or sample_payload(event_type, reg)
    prefix = event_type.split(".", 1)[0]
    envelope = make_envelope(
        event_type,
        _ENTITY_FOR_PREFIX.get(prefix, "reservation"),
        f"{prefix}-sample-0001",
        payload,
        actor_id=overrides.pop("actor_id", "svc-sample"),
        idempotency_key=overrides.pop("idempotency_key", f"{event_type}-sample-0001"),
        trace_id=overrides.pop("trace_id", None),
    )
    envelope.update(overrides)
    return envelope
