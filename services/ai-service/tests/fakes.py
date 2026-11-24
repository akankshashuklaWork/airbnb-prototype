"""In-memory stand-ins so the unit tests need no Kafka or Mongo."""
from __future__ import annotations

import json
from typing import Any

from app.store.tasks import DuplicateTask


class FakeKafka:
    """Records what would have been sent. Sits behind the real ValidatingProducer, so every event passed the contract."""

    def __init__(self):
        self.sent, self.fail = [], False

    def produce(self, topic, value, key, headers, on_delivery):
        if self.fail:
            raise RuntimeError("broker is down")
        self.sent.append((topic, json.loads(value), key.decode()))

    def poll(self, _t):
        return 0

    def flush(self, _t=None):
        return 0


class MemoryTaskStore:
    def __init__(self):
        self.rows: dict[str, dict[str, Any]] = {}
        self.stored: list[dict[str, Any]] = []
        self.down = False

    def _check(self):
        if self.down:
            raise RuntimeError("mongo is down")

    def insert(self, task):
        self._check()
        if self.find_by_key(task["guest_id"], task["idempotency_key"]):
            raise DuplicateTask("dup")
        self.rows[task["task_id"]] = dict(task)

    def find_by_key(self, guest_id, key):
        self._check()
        return next((dict(t) for t in self.rows.values() if (t["guest_id"], t["idempotency_key"]) == (guest_id, key)), None)

    def get(self, task_id):
        self._check()
        return dict(self.rows[task_id]) if task_id in self.rows else None

    def mark_published(self, task_id):
        self.rows[task_id]["published"] = True

    def messages(self, task_id, round=None):
        self._check()
        rows = [m for m in self.stored if m["task_id"] == task_id and round in (None, m.get("round"))]
        return sorted(rows, key=lambda m: (m["timestamp"], m["seq"]))

    def messages_after(self, task_id, seq):
        self._check()
        return sorted((m for m in self.stored if m["task_id"] == task_id and m["seq"] > seq), key=lambda m: m["seq"])


class MemoryRecorderStore:
    """Same behaviour as MongoRecorderStore; test_recorder.py runs every check on both."""

    def __init__(self, tasks=None):
        self.tasks = tasks or {}
        self.messages: list[dict[str, Any]] = []

    def add_message(self, row):
        if any(m["idempotency_key"] == row["idempotency_key"] for m in self.messages):
            return False
        task = self.tasks.get(row["task_id"])
        if task:
            task["message_seq"] = task.get("message_seq", 0) + 1
        self.messages.append({**row, "seq": task["message_seq"] if task else None})
        return True

    def advance(self, task_id, state, at, reason):
        from app.recorder.store import ORDER

        task = self.tasks.get(task_id)
        if task and task["state"] in ORDER[: ORDER.index(state)]:
            task["state"] = state
            task["state_history"].append({"state": state, "at": at.isoformat(), "reason": reason})

    def update_task(self, task_id, fields, maximum=None):
        task = self.tasks.get(task_id)
        if not task:
            return
        for path, value in fields.items():
            target = task
            for part in path.split(".")[:-1]:
                target = target.setdefault(part, {})
            target[path.split(".")[-1]] = value
        for key, value in (maximum or {}).items():
            task[key] = max(task.get(key, value), value)

    def count_messages(self, task_id, event_type):
        return sum(1 for m in self.messages if m["task_id"] == task_id and m["event_type"] == event_type)


class MemoryApprovalStore:
    def __init__(self):
        self.rows: dict[str, dict[str, Any]] = {}

    def claim(self, approval):
        return self.rows.setdefault(approval["task_id"], dict(approval))

    def get(self, task_id):
        return dict(self.rows[task_id]) if task_id in self.rows else None

    def mark_published(self, approval_id):
        next(a for a in self.rows.values() if a["approval_id"] == approval_id)["published"] = True
