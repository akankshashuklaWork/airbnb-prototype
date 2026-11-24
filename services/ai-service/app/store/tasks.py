"""ai_tasks storage (database-design 6). A Protocol so unit tests can use memory and real runs use MongoDB."""
from __future__ import annotations

from typing import Any, Protocol

from ..config import Settings


class DuplicateTask(Exception):
    """A task with this (guest_id, idempotency_key) already exists."""


class TaskStore(Protocol):
    def insert(self, task: dict[str, Any]) -> None: ...
    def find_by_key(self, guest_id: str, key: str) -> dict[str, Any] | None: ...
    def get(self, task_id: str) -> dict[str, Any] | None: ...
    def mark_published(self, task_id: str) -> None: ...
    def messages(self, task_id: str, round: int | None = None) -> list[dict[str, Any]]: ...
    def messages_after(self, task_id: str, seq: int) -> list[dict[str, Any]]: ...


class MongoTaskStore:
    def __init__(self, database):
        self.tasks, self.messages_col = database["ai_tasks"], database["debate_messages"]

    @classmethod
    def connect(cls, settings: Settings) -> MongoTaskStore:
        from pymongo import MongoClient

        # Lazy: creating the client does not connect, so building the app never needs a database.
        client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
        return cls(client[settings.mongo_db])

    def ensure_indexes(self) -> None:
        # Partial, because tasks created before this field existed have no idempotency_key at all.
        self.tasks.create_index(
            [("guest_id", 1), ("idempotency_key", 1)], unique=True, name="guest_idempotency_key",
            partialFilterExpression={"idempotency_key": {"$exists": True}},
        )

    def insert(self, task: dict[str, Any]) -> None:
        from pymongo.errors import DuplicateKeyError

        try:
            self.tasks.insert_one(dict(task))
        except DuplicateKeyError as exc:
            raise DuplicateTask(str(exc)) from exc

    def find_by_key(self, guest_id: str, key: str) -> dict[str, Any] | None:
        return self.tasks.find_one({"guest_id": guest_id, "idempotency_key": key}, {"_id": 0})

    def get(self, task_id: str) -> dict[str, Any] | None:
        return self.tasks.find_one({"task_id": task_id}, {"_id": 0})

    def mark_published(self, task_id: str) -> None:
        self.tasks.update_one({"task_id": task_id}, {"$set": {"published": True}})

    def messages(self, task_id: str, round: int | None = None) -> list[dict[str, Any]]:
        """Stored debate messages, oldest first by the time they were sent (Kafka does not order across topics)."""
        query = {"task_id": task_id} | ({} if round is None else {"round": round})
        return list(self.messages_col.find(query, {"_id": 0}).sort([("timestamp", 1), ("seq", 1)]))

    def messages_after(self, task_id: str, seq: int) -> list[dict[str, Any]]:
        return list(self.messages_col.find({"task_id": task_id, "seq": {"$gt": seq}}, {"_id": 0}).sort("seq", 1))
