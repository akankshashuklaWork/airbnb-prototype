"""In-memory stand-in for the Mongo store, so the unit tests need no database."""
from __future__ import annotations

from typing import Any

from app.store.mongo import merge_timeline


class MemoryStore:
    def __init__(self):
        self.steps: list[dict[str, Any]] = []
        self.events: list[dict[str, Any]] = []
        self.ai_messages, self.ai_approvals, self.ai_run = [], [], None
        self.down = False

    def write_step(self, record):
        self.steps.append(record)

    def window(self, now, minutes):
        if self.down:
            raise RuntimeError("mongo is down")
        return self.events, self.steps

    def ai_window(self, now, days):
        if self.down:
            raise RuntimeError("mongo is down")
        return self.ai_messages, self.ai_approvals, self.ai_run

    def market_events(self, event_types):
        if self.down:
            raise RuntimeError("mongo is down")
        return [e for e in self.events if e.get("event_type") in event_types]

    def timeline(self, trace_id):
        if self.down:
            raise RuntimeError("mongo is down")
        return merge_timeline(
            [e for e in self.events if e["trace_id"] == trace_id], [s for s in self.steps if s["trace_id"] == trace_id]
        )


class FakeKafkaStats:
    def __init__(self, lag=None, dlq=0):
        self.lag, self.dlq, self.down = lag or [], dlq, False

    def snapshot(self):
        if self.down:
            raise RuntimeError("kafka is down")
        return {"consumer_lag": self.lag, "dlq_count": self.dlq}
