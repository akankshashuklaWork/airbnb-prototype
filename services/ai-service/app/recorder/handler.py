"""ai-recorder: the only writer of debate_messages, and the one that moves ai_tasks forward (REQ-AI-13).

Every message is stored, then the task is updated from it. Both steps are safe to repeat, so a redelivered message
changes nothing: counts are recounted from stored messages (not incremented) and the state can only move forward.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from platform_kit import PermanentError

from .store import RecorderStore

STATE_BY_EVENT = {
    "ai.requests.parsed": ("PLANNING", "request parsed"),
    "debate.round.0.opinion": ("IN_DEBATE", "first opinion published"),
    "debate.round.1.challenge": ("IN_DEBATE", "challenge issued"),
    "ai.results.final": ("AWAITING_APPROVAL", "chair decided"),
    "ai.results.approval": ("COMPLETED", "guest decided"),
}
ROUND_BY_EVENT = {"debate.round.0.opinion": 0, "debate.round.1.challenge": 1, "debate.round.2.response": 2,
                  "debate.round.2.vote": 2}


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def iso(value: datetime) -> str:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Recorder:
    def __init__(self, store: RecorderStore):
        self.store = store

    def handle(self, envelope: dict[str, Any], msg: Any) -> None:
        """MessageProcessor handler: msg is the Kafka message (topic, partition, offset)."""
        payload, event_type = envelope["payload"], envelope["event_type"]
        task_id, at = payload.get("task_id"), parse_time(envelope["timestamp"])
        if not isinstance(task_id, str):
            raise PermanentError("message has no payload.task_id, so it belongs to no task")
        self.store.add_message({
            "idempotency_key": envelope["idempotency_key"], "trace_id": envelope["trace_id"], "task_id": task_id,
            "round": ROUND_BY_EVENT.get(event_type), "topic": msg.topic(), "event_type": event_type,
            "producer": envelope["actor_id"], "kafka_partition": msg.partition(), "kafka_offset": msg.offset(),
            "timestamp": at, "payload": payload,
        })
        fields: dict[str, Any] = {}
        agent = payload.get("agent")
        if event_type == "ai.requests.parsed":
            fields |= {"requirements": payload["requirements"], "pool_id": payload["pool_id"],
                       "warnings": payload.get("warnings", []),
                       "agents.parser": {"status": "COMPLETED", "published_at": iso(at)}}
        elif event_type == "debate.round.0.opinion":
            fields["agents." + agent] = {"status": "COMPLETED", "published_at": iso(at), "top1": payload["top1"],
                                         "confidence": payload["confidence"]}
        elif event_type == "debate.round.1.challenge":
            fields["challenges_count"] = self.store.count_messages(task_id, event_type)
        elif event_type in ("debate.round.2.response", "debate.round.2.vote"):
            fields[f"agents.{agent}.status"] = "COMPLETED"
            if event_type.endswith("vote"):
                fields["votes_count"] = self.store.count_messages(task_id, event_type)
        elif event_type == "ai.results.final":
            missing = [a for a in payload["missing_agents"] if isinstance(a, str)]
            fields |= {"plan_id": payload["plan_id"], "missing_agents": missing,
                       "result_message_id": envelope["idempotency_key"]}
            fields |= {f"agents.{a}.status": "TIMED_OUT" for a in missing} | {"agents.chair.status": "COMPLETED"}
        maximum = {"round": ROUND_BY_EVENT[event_type]} if event_type in ROUND_BY_EVENT else None
        if fields or maximum:
            self.store.update_task(task_id, fields, maximum)
        if event_type in STATE_BY_EVENT:
            state, reason = STATE_BY_EVENT[event_type]
            self.store.advance(task_id, state, at, reason)
