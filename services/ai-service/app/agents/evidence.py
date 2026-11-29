from __future__ import annotations

from typing import Any, Protocol

from platform_kit import PermanentError, TransientError
from pymongo.database import Database


class DebateEvidenceReader(Protocol):
    def get_messages(self, task_id: str, trace_id: str, message_ids: list[str]) -> list[dict[str, Any]]: ...


class DebateHistoryReader(Protocol):
    def task_messages(self, task_id: str, trace_id: str, event_types: list[str]) -> list[dict[str, Any]]: ...


class MongoDebateEvidenceReader:
    def __init__(self, database: Database):
        self.messages = database["debate_messages"]

    def get_messages(self, task_id: str, trace_id: str, message_ids: list[str]) -> list[dict[str, Any]]:
        if not message_ids or any(not isinstance(message_id, str) or not message_id for message_id in message_ids):
            raise PermanentError("debate evidence references must be non-empty message ids")
        rows = list(self.messages.find(
            {"task_id": task_id, "trace_id": trace_id, "idempotency_key": {"$in": message_ids}},
            {"_id": 0},
        ))
        found = {row["idempotency_key"] for row in rows}
        missing = sorted(set(message_ids) - found)
        if missing:
            raise TransientError("debate evidence has not been persisted yet")
        return rows

    def task_messages(self, task_id: str, trace_id: str, event_types: list[str]) -> list[dict[str, Any]]:
        """Every stored message of one task with one of these event types, oldest first."""
        return list(self.messages.find(
            {"task_id": task_id, "trace_id": trace_id, "event_type": {"$in": event_types}},
            {"_id": 0},
        ).sort("seq", 1))
