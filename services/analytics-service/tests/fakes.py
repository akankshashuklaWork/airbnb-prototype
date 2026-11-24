"""In-memory stand-in for the Mongo store, so the unit tests need no database."""
from __future__ import annotations

from typing import Any

from app.store.mongo import merge_timeline


class MemoryStore:
    def __init__(self):
        self.steps: list[dict[str, Any]] = []
        self.events: list[dict[str, Any]] = []
        self.down = False

    def write_step(self, record):
        self.steps.append(record)

    def timeline(self, trace_id):
        if self.down:
            raise RuntimeError("mongo is down")
        return merge_timeline(
            [e for e in self.events if e["trace_id"] == trace_id], [s for s in self.steps if s["trace_id"] == trace_id]
        )
