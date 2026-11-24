"""Platform dashboard numbers (REQ-ANL-06) from the two Mongo logs. Pure functions, no database, easy to test.

Definitions (also in docs/project-progress.md):
- events_by_topic: event_log rows in the window, per topic (dead-letter topics included, so DLQ volume is visible).
- throughput_per_min: event_log rows per minute, every minute of the window present (zero when quiet).
- retry_count: step_log ATTEMPT_FAILED minus DLQ_TRANSIENT_EXHAUSTED (the last failed attempt is not retried).
- rejected_envelopes: step_log REJECTED (ingest) + REJECTED_ENVELOPE (consumers).
- avg_workflow_latency_ms: mean latency_ms over step_log rows that have one. This is per step, not end to end.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from typing import Any

from ..store.mongo import to_datetime

REJECTED = ("REJECTED", "REJECTED_ENVELOPE")


def minute_floor(when: datetime) -> datetime:
    return when.replace(second=0, microsecond=0)


def summarize(events: list[dict[str, Any]], steps: list[dict[str, Any]], now: datetime, minutes: int) -> dict[str, Any]:
    since = now - timedelta(minutes=minutes)
    ev = [e for e in events if to_datetime(e["timestamp"]) >= since]
    st = [s for s in steps if to_datetime(s["timestamp"]) >= since]
    per_minute = Counter(minute_floor(to_datetime(e["timestamp"])) for e in ev)
    first = minute_floor(now) - timedelta(minutes=minutes - 1)
    series = [first + timedelta(minutes=i) for i in range(minutes)]
    status = Counter(s.get("status") for s in st)
    latencies = [s["latency_ms"] for s in st if isinstance(s.get("latency_ms"), (int, float))]
    return {
        "window_minutes": minutes,
        "events_by_topic": dict(sorted(Counter(e["topic"] for e in ev).items())),
        "throughput_per_min": [
            {"minute": m.isoformat().replace("+00:00", "Z"), "count": per_minute.get(m, 0)} for m in series
        ],
        "retry_count": max(0, status["ATTEMPT_FAILED"] - status["DLQ_TRANSIENT_EXHAUSTED"]),
        "rejected_envelopes": sum(status[k] for k in REJECTED),
        "avg_workflow_latency_ms": round(sum(latencies) / len(latencies), 2) if latencies else None,
    }
