"""What the recorder needs from storage. MongoRecorderStore is the real one; tests run the same checks on both."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol

# A task only moves forward. FAILED and TIMED_OUT are final and never overwritten by a late message.
ORDER = ["WAITING", "PLANNING", "IN_DEBATE", "AWAITING_APPROVAL", "COMPLETED"]


class RecorderStore(Protocol):
    def add_message(self, row: dict[str, Any]) -> bool:
        """Store one debate message and give it the next seq of its task. False if it was already stored."""

    def advance(self, task_id: str, state: str, at: datetime, reason: str) -> None: ...
    def update_task(self, task_id: str, fields: dict[str, Any], maximum: dict[str, int] | None = None) -> None: ...
    def count_messages(self, task_id: str, event_type: str) -> int: ...


class MongoRecorderStore:
    def __init__(self, database):
        self.messages, self.tasks = database["debate_messages"], database["ai_tasks"]

    def ensure_indexes(self) -> None:
        self.messages.create_index("idempotency_key", unique=True)
        self.messages.create_index([("task_id", 1), ("seq", 1)])

    def add_message(self, row: dict[str, Any]) -> bool:
        from pymongo import ReturnDocument
        from pymongo.errors import DuplicateKeyError

        if self.messages.find_one({"idempotency_key": row["idempotency_key"]}, {"_id": 1}):
            return False
        counter = self.tasks.find_one_and_update({"task_id": row["task_id"]}, {"$inc": {"message_seq": 1}},
                                                 return_document=ReturnDocument.AFTER, projection={"message_seq": 1})
        try:  # a crash between the two writes only leaves a gap in seq, never a duplicate
            self.messages.insert_one({**row, "seq": counter["message_seq"] if counter else None})
        except DuplicateKeyError:
            return False
        return True

    def advance(self, task_id: str, state: str, at: datetime, reason: str) -> None:
        earlier = ORDER[: ORDER.index(state)]
        self.tasks.update_one(
            {"task_id": task_id, "state": {"$in": earlier}},
            {"$set": {"state": state, "updated_datetime": at},
             "$push": {"state_history": {"state": state, "at": at.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                                         "reason": reason}}},
        )

    def update_task(self, task_id: str, fields: dict[str, Any], maximum: dict[str, int] | None = None) -> None:
        update: dict[str, Any] = {"$set": fields}
        if maximum:
            update["$max"] = maximum
        self.tasks.update_one({"task_id": task_id}, update)

    def count_messages(self, task_id: str, event_type: str) -> int:
        return self.messages.count_documents({"task_id": task_id, "event_type": event_type})
