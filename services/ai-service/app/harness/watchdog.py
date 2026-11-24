"""Closes tasks that cannot finish: TIMED_OUT after the task deadline, FAILED when the plan stopped (REQ-AI-16/18).

Run it as its own process:  python -m app.harness.watchdog   (env TASK_TIMEOUT_S, MONGO_URL, MONGO_DB, KAFKA not needed)

Only a task that is still WAITING, PLANNING or IN_DEBATE can be closed. A task waiting for the guest (AWAITING_APPROVAL)
is not late, it is waiting for a human. TIMED_OUT and FAILED are final: the recorder's forward-only rule cannot move a task
out of them, and the agent runner drops later messages for it. The close is a conditional update, so a task that moved
on between the check and the write is left alone.
"""
from __future__ import annotations

import signal
import threading
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from ..config import Settings, load_settings
from ..domain.requests import AGENTS
from .plan import iso

OPEN = ["WAITING", "PLANNING", "IN_DEBATE"]


class WatchdogStore(Protocol):
    def overdue(self, cutoff: datetime) -> list[dict[str, Any]]: ...
    def stopped(self) -> list[tuple[dict[str, Any], dict[str, Any]]]: ...
    def close(self, task_id: str, state: str, at: datetime, reason: str, fields: dict[str, Any]) -> bool: ...


class MongoWatchdogStore:
    def __init__(self, database):
        self.tasks, self.plans = database["ai_tasks"], database["ai_plans"]

    def overdue(self, cutoff: datetime) -> list[dict[str, Any]]:
        return list(self.tasks.find({"state": {"$in": OPEN}, "created_datetime": {"$lt": cutoff}}, {"_id": 0}))

    def stopped(self) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        pairs = []
        for plan in self.plans.find({"status": "STOPPED"}, {"_id": 0}):
            task = self.tasks.find_one({"task_id": plan["task_id"], "state": {"$in": OPEN}}, {"_id": 0})
            if task:
                pairs.append((task, plan))
        return pairs

    def close(self, task_id: str, state: str, at: datetime, reason: str, fields: dict[str, Any]) -> bool:
        entry = {"state": state, "at": iso(at), "reason": reason}
        done = self.tasks.update_one({"task_id": task_id, "state": {"$in": OPEN}},
                                     {"$set": {"state": state, "updated_datetime": at, **fields},
                                      "$push": {"state_history": entry}})
        return done.matched_count == 1


class Watchdog:
    def __init__(self, store: WatchdogStore, timeout_s: float, clock=lambda: datetime.now(UTC)):
        self.store, self.timeout_s, self.clock = store, timeout_s, clock

    def sweep(self) -> list[tuple[str, str]]:
        """One pass. Returns (task_id, new_state) for every task closed now. Safe to repeat."""
        now, closed = self.clock(), []
        for task, plan in self.store.stopped():  # a stopped plan is the more specific reason, so it goes first
            stop = next((c for c in reversed(plan["changes"]) if c["change"] == "SAFE_STOP"), None)
            why = f"plan stopped at step {stop['step_id']}: {stop['reason']}" if stop else "plan stopped"
            if self.store.close(task["task_id"], "FAILED", now, why, {}):
                closed.append((task["task_id"], "FAILED"))
        for task in self.store.overdue(now - timedelta(seconds=self.timeout_s)):
            late = [a for a in AGENTS if task.get("agents", {}).get(a, {}).get("status", "WAITING") == "WAITING"]
            fields = {f"agents.{a}.status": "TIMED_OUT" for a in late} | {"missing_agents": late}
            if self.store.close(task["task_id"], "TIMED_OUT", now, f"no result within {self.timeout_s:g}s", fields):
                closed.append((task["task_id"], "TIMED_OUT"))
        return closed


def main(settings: Settings | None = None, every_s: float = 5.0) -> None:
    from pymongo import MongoClient

    settings = settings or load_settings()
    watchdog = Watchdog(MongoWatchdogStore(MongoClient(settings.mongo_url, tz_aware=True)[settings.mongo_db]),
                        settings.task_timeout_s)
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    while not stop.wait(every_s):
        for task_id, state in watchdog.sweep():
            print(f"{datetime.now(UTC).isoformat()} {task_id} -> {state}", flush=True)


if __name__ == "__main__":
    main()
