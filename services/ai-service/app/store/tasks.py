"""ai_tasks storage (database-design 6). A Protocol so unit tests can use memory and real runs use MongoDB."""
from __future__ import annotations

from typing import Any, Protocol

from ..config import Settings


class TaskStore(Protocol):
    def insert(self, task: dict[str, Any]) -> None: ...
    def mark_published(self, task_id: str) -> None: ...


class MongoTaskStore:
    def __init__(self, database):
        self.tasks = database["ai_tasks"]

    @classmethod
    def connect(cls, settings: Settings) -> MongoTaskStore:
        from pymongo import MongoClient

        # Lazy: creating the client does not connect, so building the app never needs a database.
        client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
        return cls(client[settings.mongo_db])

    def insert(self, task: dict[str, Any]) -> None:
        self.tasks.insert_one(dict(task))

    def mark_published(self, task_id: str) -> None:
        self.tasks.update_one({"task_id": task_id}, {"$set": {"published": True}})
