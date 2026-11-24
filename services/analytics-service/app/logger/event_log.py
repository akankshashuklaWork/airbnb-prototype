"""US-24 part 1: persist every Kafka message, dead letters included, to Mongo `event_log` exactly once (REQ-ANL-03).

The unique index (idempotency_key, topic) makes a redelivered message a no-op, so the consumer can be at-least-once
(offset committed only after this write returns) and the log still holds one row per message. A message that is not a
valid envelope is stored too, flagged `malformed`, under a key built from its position, so no message goes missing.
"""
from __future__ import annotations

import json
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from ..store.mongo import to_datetime

STORED, DUPLICATE = "STORED", "DUPLICATE"
GROUP_ID = "analytics-logger"
_RAW_LIMIT = 10_000


def ensure_indexes(event_log) -> None:
    """Same indexes as databases/mongodb/001_init.js, so the logger also works against a database made without it."""
    event_log.create_index([("idempotency_key", 1), ("topic", 1)], unique=True)
    event_log.create_index([("trace_id", 1), ("timestamp", 1)])
    event_log.create_index([("topic", 1), ("timestamp", -1)])


def _decode(value: Any) -> Any:
    try:
        return json.loads(value if isinstance(value, (str, bytes, bytearray)) else b"")
    except (ValueError, UnicodeDecodeError):
        return None


def _is_envelope(data: Any) -> bool:
    keys = ("idempotency_key", "trace_id", "event_type")
    return isinstance(data, dict) and all(isinstance(data.get(k), str) for k in keys)


def build_row(topic: str, partition: int, offset: int, value: Any, now: datetime) -> dict[str, Any]:
    base = {"topic": topic, "partition": partition, "offset": offset, "received_at": now,
            "is_dlq": topic.endswith(".dlq")}
    data = _decode(value)
    if _is_envelope(data):
        try:
            when = to_datetime(data.get("timestamp"))
        except (ValueError, TypeError):
            when = now
        return {**base, "trace_id": data["trace_id"], "event_type": data["event_type"], "timestamp": when,
                "actor_id": data.get("actor_id"), "entity": data.get("entity"), "payload": data.get("payload"),
                "idempotency_key": data["idempotency_key"], "malformed": False}
    raw = value.decode("utf-8", "replace") if isinstance(value, (bytes, bytearray)) else str(value)
    return {**base, "trace_id": None, "event_type": None, "timestamp": now,
            "idempotency_key": f"raw-{topic}-{partition}-{offset}", "malformed": True, "raw": raw[:_RAW_LIMIT]}


class EventLogWriter:
    """Plugs into platform_kit.ConsumerRunner as its `processor`: process(msg) returns only after the row is durable."""

    def __init__(self, event_log, *, clock=lambda: datetime.now(UTC)):
        self.event_log = event_log
        self.clock = clock
        self.stats: Counter[str] = Counter()

    def process(self, msg: Any) -> str:
        from pymongo.errors import DuplicateKeyError

        row = build_row(msg.topic(), msg.partition(), msg.offset(), msg.value(), self.clock())
        try:
            self.event_log.insert_one(row)
        except DuplicateKeyError:
            self.stats[DUPLICATE] += 1
            return DUPLICATE
        # Any other error propagates: the runner then does NOT commit the offset and Kafka redelivers the message.
        self.stats[STORED] += 1
        return STORED
