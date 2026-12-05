from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from ..config import Settings

AiRows = tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any] | None]


class TraceStore(Protocol):
    def write_step(self, record: dict[str, Any]) -> None: ...
    def timeline(self, trace_id: str) -> list[dict[str, Any]]: ...
    def window(self, now: datetime, minutes: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]: ...
    def ai_window(self, now: datetime, days: int) -> AiRows: ...
    def dashboard_events(self, owner: str, role: str, property_ids: list[str], now: datetime) -> list[dict]: ...
    def market_events(self, event_types: tuple[str, ...]) -> list[dict[str, Any]]: ...


def to_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(UTC)


def to_iso(value: Any) -> str:
    return to_datetime(value).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def merge_timeline(events: list[dict[str, Any]], steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = [
        {
            "source": "event_log", "timestamp": to_iso(e["timestamp"]), "event_type": e.get("event_type"),
            "topic": e.get("topic"), "actor_id": e.get("actor_id"), "entity": e.get("entity"),
            "idempotency_key": e.get("idempotency_key"),
        }
        for e in events
    ] + [
        {
            "source": "step_log", "timestamp": to_iso(s["timestamp"]), "event_type": s.get("event_type"),
            "service": s.get("service"), "status": s.get("status"), "latency_ms": s.get("latency_ms"),
            "error": s.get("error"),
        }
        for s in steps
    ]
    return sorted(rows, key=lambda r: (to_datetime(r["timestamp"]), r["source"] != "event_log"))


class MongoStore:
    def __init__(self, database):
        self.step_log = database["step_log"]
        self.event_log = database["event_log"]

    @classmethod
    def connect(cls, settings: Settings) -> MongoStore:
        from pymongo import MongoClient

        client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
        return cls(client[settings.mongo_db])

    def write_step(self, record: dict[str, Any]) -> None:
        self.step_log.insert_one({**record, "timestamp": to_datetime(record["timestamp"])})

    def timeline(self, trace_id: str) -> list[dict[str, Any]]:
        events = list(self.event_log.find({"trace_id": trace_id}, {"_id": 0, "payload": 0}))
        steps = list(self.step_log.find({"trace_id": trace_id}, {"_id": 0}))
        return merge_timeline(events, steps)

    def window(self, now: datetime, minutes: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        since = {"timestamp": {"$gte": now - timedelta(minutes=minutes)}}
        events = list(self.event_log.find(since, {"_id": 0, "topic": 1, "timestamp": 1}))
        steps = list(self.step_log.find(since, {"_id": 0, "status": 1, "latency_ms": 1, "timestamp": 1}))
        return events, steps

    def ai_window(self, now: datetime, days: int) -> AiRows:
        since = now - timedelta(days=days)
        db = self.event_log.database
        fields = {"_id": 0, "task_id": 1, "event_type": 1, "timestamp": 1, "producer": 1, "payload.agent": 1,
                  "payload.vote": 1, "payload.dissent": 1, "payload.kind": 1, "payload.disagreement": 1}
        messages = list(db["debate_messages"].find({"timestamp": {"$gte": since}}, fields))
        approvals = list(db["approvals"].find({"created_datetime": {"$gte": since}},
                                              {"_id": 0, "decision": 1, "fields.reason_category": 1}))
        run = db["eval_runs"].find_one({"config": "benchmark_summary"}, {"_id": 0},
                                       sort=[("generated_at", -1), ("_id", -1)])
        return messages, approvals, run

    def dashboard_events(self, owner: str, role: str, property_ids: list[str], now: datetime) -> list[dict]:
        from pymongo import timeout

        with timeout(3):
            clean = {"malformed": {"$ne": True}, "is_dlq": {"$ne": True}}
            if role == "host":
                scope = {"$or": [{"payload.property_id": {"$in": property_ids}},
                                  {"event_type": "message.sent", "payload.sender_id": owner},
                                  {"event_type": "message.sent", "payload.receiver_id": owner}]}
                return list(self.event_log.find({**clean, **scope}, {"_id": 0}))
            rows = list(self.event_log.find({**clean, "$or": [
                {"event_type": "property.saved", "payload.guest_id": owner},
                {"event_type": "ai.requests.created", "payload.guest_id": owner},
                {"event_type": "ai.results.approval", "payload.decided_by": owner},
            ]}, {"_id": 0}))
            tasks = {r["payload"]["task_id"] for r in rows if isinstance(r.get("payload"), dict)
                     and isinstance(r["payload"].get("task_id"), str)}
            if tasks:
                rows.extend(self.event_log.find({**clean, "payload.task_id": {"$in": sorted(tasks)},
                                                "event_type": {"$in": ["ai.requests.created", "debate.round.0.opinion",
                                                                       "ai.results.final", "ai.results.approval"]}},
                                               {"_id": 0}))
            return rows

    def market_events(self, event_types: tuple[str, ...]) -> list[dict[str, Any]]:
        from pymongo import timeout

        with timeout(3):
            query = {"malformed": {"$ne": True}, "is_dlq": {"$ne": True}, "event_type": {"$in": list(event_types)}}
            fields = {"_id": 0, "event_type": 1, "timestamp": 1, "payload": 1}
            return list(self.event_log.find(query, fields))
