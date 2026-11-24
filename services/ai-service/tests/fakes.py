"""In-memory stand-ins (FakeKafka sits behind the real ValidatingProducer, so what it records passed the contract)."""
from __future__ import annotations

import json
from typing import Any


class FakeKafka:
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
        self.down = False

    def insert(self, task):
        if self.down:
            raise RuntimeError("mongo is down")
        self.rows[task["task_id"]] = dict(task)

    def mark_published(self, task_id):
        self.rows[task_id]["published"] = True
