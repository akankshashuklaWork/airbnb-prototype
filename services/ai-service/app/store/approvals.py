"""Human decisions (Mongo `approvals`). One per task: the unique index on task_id is what stops a double decision."""
from __future__ import annotations

from typing import Any, Protocol


class ApprovalStore(Protocol):
    def claim(self, approval: dict[str, Any]) -> dict[str, Any]:
        """Store the decision if the task has none yet and return it; otherwise return the existing one."""

    def get(self, task_id: str) -> dict[str, Any] | None: ...
    def mark_published(self, approval_id: str) -> None: ...


class MongoApprovalStore:
    def __init__(self, database):
        self.approvals = database["approvals"]

    def ensure_indexes(self) -> None:
        self.approvals.create_index("task_id", unique=True)

    def claim(self, approval: dict[str, Any]) -> dict[str, Any]:
        from pymongo.errors import DuplicateKeyError

        try:
            self.approvals.insert_one(dict(approval))
            return approval
        except DuplicateKeyError:
            return self.get(approval["task_id"])

    def get(self, task_id: str) -> dict[str, Any] | None:
        return self.approvals.find_one({"task_id": task_id}, {"_id": 0})

    def mark_published(self, approval_id: str) -> None:
        self.approvals.update_one({"approval_id": approval_id}, {"$set": {"published": True}})
