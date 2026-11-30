from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol

from platform_kit import PermanentError
from pymongo.database import Database

ANALYSIS_AGENTS = frozenset({"matcher", "risk", "value"})
VOTING_AGENTS = frozenset({"matcher", "risk", "value", "auditor"})


def validate_vote_for_challenge(payload: dict[str, Any], challenge: dict[str, Any]) -> None:
    vote, choice = payload.get("vote"), payload.get("chosen_property_id")
    if vote not in {"KEEP", "SWITCH", "ABSTAIN"}:
        raise PermanentError("vote must be KEEP, SWITCH, or ABSTAIN")
    if vote == "KEEP" and choice != challenge.get("subject_property_id"):
        raise PermanentError("KEEP vote must name the challenged leader")
    if vote == "SWITCH" and challenge.get("kind") == "AUDIT":
        if not isinstance(choice, str) or not choice or choice == challenge.get("subject_property_id"):
            raise PermanentError("audit SWITCH vote must name a property other than the challenged leader")
    elif vote == "SWITCH" and (
        not challenge.get("rival_property_id") or choice != challenge.get("rival_property_id")
    ):
        raise PermanentError("SWITCH vote must name the challenged rival")
    if vote == "ABSTAIN" and choice is not None:
        raise PermanentError("ABSTAIN vote cannot name a property")


class ChairStore(Protocol):
    def initialize(
        self, task_id: str, trace_id: str, pool_id: str, now: datetime, round0_deadline: datetime
    ) -> dict[str, Any]: ...
    def get(self, task_id: str) -> dict[str, Any] | None: ...
    def record_opinion(
        self, task_id: str, agent: str, payload: dict[str, Any], message_id: str, event_at: datetime, now: datetime
    ) -> dict[str, Any] | None: ...
    def record_round2(
        self, task_id: str, event_type: str, payload: dict[str, Any], event_at: datetime, now: datetime
    ) -> dict[str, Any] | None: ...
    def set_pending(
        self, task_id: str, phase: str, next_phase: str, outputs: list[dict[str, Any]], now: datetime,
        fields: dict[str, Any] | None = None,
    ) -> bool: ...
    def pending(self) -> list[dict[str, Any]]: ...
    def due(self, now: datetime) -> list[dict[str, Any]]: ...
    def acknowledge(self, task_id: str, output_keys: list[str]) -> None: ...
    def discard_pending(self, task_id: str) -> None: ...
    def mark_failed(self, task_id: str, reason: str, now: datetime, missing_agents: list[str]) -> bool: ...


class MongoChairStore:
    def __init__(self, database: Database):
        self.tasks = database["ai_tasks"]

    def ensure_indexes(self) -> None:
        self.tasks.create_index([("chair.phase", 1), ("deadlines.round0", 1)])
        self.tasks.create_index([("chair.phase", 1), ("deadlines.round2", 1)])

    def initialize(
        self, task_id: str, trace_id: str, pool_id: str, now: datetime, round0_deadline: datetime
    ) -> dict[str, Any]:
        self.tasks.update_one(
            {"task_id": task_id, "trace_id": trace_id, "chair": {"$exists": False}},
            {"$set": {
                "chair": {
                    "phase": "COLLECTING_OPINIONS",
                    "opinions": {},
                    "responses": {},
                    "votes": {},
                    "challenges": [],
                    "pool_id": pool_id,
                    "started_at": now,
                },
                "deadlines.round0": round0_deadline,
            }},
        )
        task = self.get(task_id)
        if task is None or task.get("trace_id") != trace_id or task.get("chair") is None:
            raise PermanentError("chair state cannot be initialized for an unknown task or trace")
        if task["chair"].get("pool_id") != pool_id:
            raise PermanentError("chair state pool_id does not match the task")
        return task

    def get(self, task_id: str) -> dict[str, Any] | None:
        return self.tasks.find_one({"task_id": task_id}, {"_id": 0})

    def record_opinion(
        self, task_id: str, agent: str, payload: dict[str, Any], message_id: str, event_at: datetime, now: datetime
    ) -> dict[str, Any] | None:
        if agent not in ANALYSIS_AGENTS:
            raise PermanentError(f"unknown round-zero agent {agent!r}")
        task = self.get(task_id)
        if task is None:
            return None
        deadline = task.get("deadlines", {}).get("round0")
        if not isinstance(deadline, datetime):
            raise PermanentError("round-zero deadline is missing from chair state")
        if event_at > deadline:
            return task
        self.tasks.update_one(
            {
                "task_id": task_id,
                "chair.phase": "COLLECTING_OPINIONS",
                f"chair.opinions.{agent}": {"$exists": False},
            },
            {"$set": {
                f"chair.opinions.{agent}": {"payload": payload, "message_id": message_id},
                "updated_datetime": now,
            }},
        )
        return self.get(task_id)

    def record_round2(
        self, task_id: str, event_type: str, payload: dict[str, Any], event_at: datetime, now: datetime
    ) -> dict[str, Any] | None:
        agent = payload.get("agent")
        if agent not in VOTING_AGENTS:
            raise PermanentError(f"unknown round-two agent {agent!r}")
        task = self.get(task_id)
        chair = (task or {}).get("chair") or {}
        if task is None or chair.get("phase") != "COLLECTING_VOTES":
            return task
        deadline = task.get("deadlines", {}).get("round2")
        if not isinstance(deadline, datetime):
            raise PermanentError("round-two deadline is missing from chair state")
        if event_at > deadline:
            return task
        challenges = chair.get("challenges", [])
        if event_type == "debate.round.2.response":
            challenge_id = payload.get("challenge_id")
            if not isinstance(challenge_id, str) or not challenge_id:
                raise PermanentError("round-two response has no challenge_id")
            challenge = next(
                (item for item in challenges if item.get("challenge_id") == challenge_id),
                None,
            )
            if challenge is None or challenge.get("to_agent") != agent:
                raise PermanentError("round-two response does not match an issued challenge")
            path, value = f"chair.responses.{challenge_id}", payload
        elif event_type == "debate.round.2.vote":
            challenge = next((item for item in challenges if item.get("to_agent") == agent), None)
            if challenge is None:
                raise PermanentError("round-two vote came from an agent without an issued challenge")
            validate_vote_for_challenge(payload, challenge)
            path, value = f"chair.votes.{agent}", payload
        else:
            raise PermanentError(f"unsupported round-two event {event_type!r}")
        self.tasks.update_one(
            {"task_id": task_id, "chair.phase": "COLLECTING_VOTES", path: {"$exists": False}},
            {"$set": {path: value, "updated_datetime": now}},
        )
        return self.get(task_id)

    def set_pending(
        self,
        task_id: str,
        phase: str,
        next_phase: str,
        outputs: list[dict[str, Any]],
        now: datetime,
        fields: dict[str, Any] | None = None,
    ) -> bool:
        if not outputs:
            raise ValueError("a pending output batch cannot be empty")
        update_fields = {
            "chair.phase": next_phase,
            "chair.pending": {"created_at": now, "outputs": outputs},
            "updated_datetime": now,
        }
        update_fields.update(fields or {})
        result = self.tasks.update_one(
            {
                "task_id": task_id,
                "chair.phase": phase,
                "chair.pending": {"$exists": False},
            },
            {"$set": update_fields},
        )
        return result.modified_count == 1

    def pending(self) -> list[dict[str, Any]]:
        return list(self.tasks.find(
            {"chair.pending.outputs": {"$exists": True, "$ne": []}},
            {"_id": 0},
        ))

    def due(self, now: datetime) -> list[dict[str, Any]]:
        first_round = self.tasks.find(
            {
                "chair.phase": "COLLECTING_OPINIONS",
                "deadlines.round0": {"$lte": now},
                "state": {"$in": ["WAITING", "PLANNING", "IN_DEBATE"]},
            },
            {"_id": 0},
        )
        second_round = self.tasks.find(
            {
                "chair.phase": "COLLECTING_VOTES",
                "deadlines.round2": {"$lte": now},
                "state": {"$in": ["WAITING", "PLANNING", "IN_DEBATE"]},
            },
            {"_id": 0},
        )
        tasks = {task["task_id"]: task for task in first_round}
        tasks.update({task["task_id"]: task for task in second_round})
        return list(tasks.values())

    def acknowledge(self, task_id: str, output_keys: list[str]) -> None:
        if not output_keys:
            return
        self.tasks.update_one(
            {"task_id": task_id, "chair.pending.outputs": {"$exists": True, "$ne": []}},
            {"$pull": {"chair.pending.outputs": {"idempotency_key": {"$in": output_keys}}}},
        )
        task = self.get(task_id)
        if task is not None and not task.get("chair", {}).get("pending", {}).get("outputs"):
            self.tasks.update_one(
                {"task_id": task_id, "chair.pending.outputs": []},
                {"$unset": {"chair.pending": ""}},
            )

    def discard_pending(self, task_id: str) -> None:
        self.tasks.update_one(
            {"task_id": task_id, "state": {"$in": ["COMPLETED", "FAILED", "TIMED_OUT"]}},
            {"$unset": {"chair.pending": ""}},
        )

    def mark_failed(self, task_id: str, reason: str, now: datetime, missing_agents: list[str]) -> bool:
        agent_fields = {f"agents.{agent}.status": "TIMED_OUT" for agent in missing_agents}
        agent_fields["agents.chair.status"] = "FAILED"
        result = self.tasks.update_one(
            {"task_id": task_id, "chair.phase": "COLLECTING_OPINIONS",
             "state": {"$in": ["WAITING", "PLANNING", "IN_DEBATE"]}},
            {
                "$set": {
                    "chair.phase": "FAILED",
                    "chair.failure": reason,
                    "state": "FAILED",
                    "updated_datetime": now,
                    "missing_agents": missing_agents,
                    **agent_fields,
                },
                "$push": {"state_history": {"state": "FAILED", "at": now.isoformat(timespec="milliseconds").replace(
                    "+00:00", "Z"), "reason": reason}},
            },
        )
        return result.modified_count == 1
