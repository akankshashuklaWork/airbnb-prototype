"""Shapes stored messages for the API and the WebSocket (docs/api-specification.md 8 and 9.2)."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from api_contract import ApiError, ErrorCode

WIRE_TYPE = {"ai.results.final": "final", "ai.results.explained": "explained"}


def iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def when(item: dict[str, Any]) -> datetime:
    value = item.get("timestamp") or item["at"]
    return value if isinstance(value, datetime) else datetime.fromisoformat(value.replace("Z", "+00:00"))


def wire(row: dict[str, Any]) -> dict[str, Any]:
    """One stored message as the client sees it. `seq` is its stable id: a client can drop a seq it already has."""
    payload = row["payload"]
    return {"seq": row.get("seq"), "type": WIRE_TYPE.get(row["event_type"], "debate_message"), "trace_id": row["trace_id"],
            "task_id": row["task_id"], "topic": row["topic"], "event_type": row["event_type"],
            "agent": payload.get("agent") or row["producer"], "round": row.get("round"), "timestamp": iso(when(row)),
            "payload": payload}


def state_change(entry: dict[str, Any]) -> dict[str, Any]:
    return {"type": "state_change", "state": entry["state"], "at": entry["at"], "reason": entry.get("reason")}


def replay(task: dict[str, Any], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Everything stored for the task, messages and state changes together, oldest first."""
    items = [(when(r), wire(r)) for r in rows] + [(when(h), state_change(h)) for h in task["state_history"]]
    return [item | {"replay": True} for _, item in sorted(items, key=lambda pair: pair[0])]


def results_view(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """GET /ai/results: the chair's final result, the explanation if there is one, the guest's decision if there is one."""
    latest = {r["event_type"]: r["payload"] for r in rows}
    if "ai.results.final" not in latest:
        raise ApiError.conflict(ErrorCode.RESULT_NOT_READY, "The debate has not produced a result yet")
    return {"final": latest["ai.results.final"], "explanation": latest.get("ai.results.explained"),
            "approval": latest.get("ai.results.approval")}
