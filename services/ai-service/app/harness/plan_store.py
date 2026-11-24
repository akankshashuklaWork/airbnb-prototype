"""Plans in Mongo `ai_plans` (database-design 6). Saving also puts the summary on the task, which is what the API shows."""
from __future__ import annotations

from typing import Any, Protocol

from .plan import summary


class PlanConflict(Exception):
    """Someone else saved this plan since it was read."""


class PlanStore(Protocol):
    def save(self, plan: dict[str, Any]) -> None: ...
    def get_by_trace(self, trace_id: str) -> dict[str, Any] | None: ...


class MongoPlanStore:
    def __init__(self, database):
        self.plans, self.tasks = database["ai_plans"], database["ai_tasks"]

    def ensure_indexes(self) -> None:
        self.plans.create_index("plan_id", unique=True)
        self.plans.create_index("trace_id")

    def save(self, plan: dict[str, Any]) -> None:
        """Store the plan; `version` must be the one that was read (a new plan has 0). Raises PlanConflict if it moved."""
        from pymongo.errors import DuplicateKeyError

        stored = {**plan, "version": plan["version"] + 1}
        try:
            if plan["version"] == 0:
                self.plans.insert_one(dict(stored))
            elif not self.plans.replace_one({"plan_id": plan["plan_id"], "version": plan["version"]}, stored).matched_count:
                raise PlanConflict(plan["plan_id"])
        except DuplicateKeyError as exc:
            raise PlanConflict(plan["plan_id"]) from exc
        plan["version"] = stored["version"]
        self.tasks.update_one({"task_id": plan["task_id"]}, {"$set": {"plan_id": plan["plan_id"], "plan": summary(plan)}})

    def get_by_trace(self, trace_id: str) -> dict[str, Any] | None:
        return self.plans.find_one({"trace_id": trace_id}, {"_id": 0})
