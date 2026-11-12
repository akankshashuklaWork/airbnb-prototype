"""Structured step log (R-8.6): trace_id, event_type, service, timestamp, latency, status, error for every important step.

S0 writes JSON lines to stdout. A later slice swaps the sink for the Mongo `step_log` writer (ADR-013) without
touching any caller.
"""
from __future__ import annotations

import json
import sys
from collections.abc import Callable
from typing import Any

from event_contracts import utc_now_iso

Sink = Callable[[dict[str, Any]], None]


def stdout_sink(record: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(record, separators=(",", ":"), default=str) + "\n")
    sys.stdout.flush()


class StepLogger:
    def __init__(self, service: str, sink: Sink | None = None):
        self.service = service
        self.sink = sink or stdout_sink

    def log(
        self,
        *,
        trace_id: str | None,
        event_type: str,
        status: str,
        latency_ms: float | None = None,
        error: str | None = None,
        **extra: Any,
    ) -> dict[str, Any]:
        record = {
            "trace_id": trace_id,
            "event_type": event_type,
            "service": self.service,
            "timestamp": utc_now_iso(),
            "latency_ms": None if latency_ms is None else round(latency_ms, 2),
            "status": status,
            "error": error,
            **extra,
        }
        try:
            self.sink(record)
        except Exception:  # logging must never break message handling
            pass
        return record
