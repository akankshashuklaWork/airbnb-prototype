"""POST /ai/requests: create the task, publish ai.requests.created, answer the same way if the client retries."""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from datetime import UTC, datetime
from typing import Any

from api_contract import ApiError, ErrorCode
from event_contracts import get_registry, make_envelope, new_trace_id
from platform_kit.steplog import StepLogger

from ..events.publisher import EventPublisher
from ..models.requests import AIRequest
from ..store.tasks import DuplicateTask, TaskStore

EVENT_TYPE = "ai.requests.created"
AGENTS = ("parser", "matcher", "risk", "value", "auditor", "chair")


def fingerprint(body: AIRequest) -> str:
    return hashlib.sha256(json.dumps(body.model_dump(), sort_keys=True).encode()).hexdigest()


def iso(value: Any) -> str:
    return value.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def task_view(task: dict[str, Any]) -> dict[str, Any]:
    """GET /ai/tasks/{id}. Fields later stories fill in (plan, agents, votes) show their starting values until then."""
    agents = {a: {"status": "WAITING", **task.get("agents", {}).get(a, {})} for a in AGENTS}
    return {
        "task_id": task["task_id"], "trace_id": task["trace_id"], "state": task["state"],
        "state_history": task["state_history"], "requirements": task.get("requirements"), "plan": task.get("plan"),
        "warnings": task.get("warnings", []),
        "agents": agents, "round": task.get("round", 0), "challenges_count": task.get("challenges_count", 0),
        "votes_count": task.get("votes_count", 0), "missing_agents": task.get("missing_agents", []),
        "result_available": bool(task.get("result_message_id")),
    }


class RequestService:
    def __init__(self, publisher: EventPublisher, store: TaskStore, steps: StepLogger, *, fault_injection: bool = False,
                 clock=lambda: datetime.now(UTC)):
        self.publisher, self.store, self.steps = publisher, store, steps
        self.fault_injection, self.clock = fault_injection, clock

    def submit(self, guest_id: str, key: str, body: AIRequest) -> dict[str, Any]:
        started = time.perf_counter()
        if body.inject_fault is not None and not self.fault_injection:
            raise ApiError.unprocessable(ErrorCode.VALIDATION_ERROR, "inject_fault is not enabled on this server")
        fp = fingerprint(body)
        task = self.store.find_by_key(guest_id, key)
        if task is None:
            try:
                self.store.insert(task := self._new_task(guest_id, key, fp, body))
            except DuplicateTask:  # a parallel request with the same key won the race: act on its task
                task = self.store.find_by_key(guest_id, key)
        if task is None or task["request_fingerprint"] != fp:
            message = "This Idempotency-Key was used with a different request"
            raise ApiError.conflict(ErrorCode.IDEMPOTENCY_KEY_REUSED, message)
        self._publish_once(task, started)
        return {"task_id": task["task_id"], "trace_id": task["trace_id"], "state": task["state"],
                "stream_url": f"/ai/tasks/{task['task_id']}/stream"}

    def _new_task(self, guest_id: str, key: str, fp: str, body: AIRequest) -> dict[str, Any]:
        now = self.clock()
        return {
            "task_id": f"task-{uuid.uuid4()}", "trace_id": new_trace_id(), "guest_id": guest_id,
            "request_text": body.request_text, "options": body.options(), "requirements": None, "pool_id": None,
            "plan_id": None, "state": "WAITING", "state_history": [{"state": "WAITING", "at": iso(now)}],
            "missing_agents": [], "result_message_id": None, "created_datetime": now, "updated_datetime": now,
            "idempotency_key": key, "request_fingerprint": fp, "published": False,
        }

    def _publish_once(self, task: dict[str, Any], started: float) -> None:
        if task["published"]:
            self._step(task, "REPLAYED", started)
            return
        # Not yet confirmed on the bus (first try, or an earlier try hit an outage). The envelope key is fixed per task,
        # so a second publish after an unclear failure is dropped by consumers.
        payload = {"task_id": task["task_id"], "guest_id": task["guest_id"], "request_text": task["request_text"],
                   **task.get("options", {})}
        envelope = make_envelope(EVENT_TYPE, "ai_task", task["task_id"], payload, actor_id=task["guest_id"],
                                 idempotency_key=f"{EVENT_TYPE}-{task['task_id']}", trace_id=task["trace_id"])
        try:
            self.publisher.publish(get_registry().topic_for_event_type(EVENT_TYPE), envelope)
        except ApiError as exc:
            self._step(task, "FAILED", started, exc.code)
            raise
        self.store.mark_published(task["task_id"])
        self._step(task, "PUBLISHED", started)

    def _step(self, task: dict[str, Any], status: str, started: float, error: str | None = None) -> None:
        self.steps.log(trace_id=task["trace_id"], event_type=EVENT_TYPE, status=status, error=error,
                       latency_ms=(time.perf_counter() - started) * 1000, source="ai/requests")
