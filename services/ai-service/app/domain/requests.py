"""POST /ai/requests: create the task and publish ai.requests.created (docs/api-specification.md 8)."""
from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime
from typing import Any

from api_contract import ApiError
from event_contracts import get_registry, make_envelope, new_trace_id
from platform_kit.steplog import StepLogger

from ..events.publisher import EventPublisher
from ..models.requests import AIRequest
from ..store.tasks import TaskStore

EVENT_TYPE = "ai.requests.created"


def iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class RequestService:
    def __init__(self, publisher: EventPublisher, store: TaskStore, steps: StepLogger, clock=lambda: datetime.now(UTC)):
        self.publisher, self.store, self.steps, self.clock = publisher, store, steps, clock

    def submit(self, guest_id: str, key: str, body: AIRequest) -> dict[str, Any]:
        started = time.perf_counter()
        now = self.clock()
        task = {
            "task_id": f"task-{uuid.uuid4()}", "trace_id": new_trace_id(), "guest_id": guest_id,
            "request_text": body.request_text, "options": body.options(), "requirements": None, "pool_id": None,
            "plan_id": None, "state": "WAITING", "state_history": [{"state": "WAITING", "at": iso(now)}],
            "missing_agents": [], "result_message_id": None, "created_datetime": now, "updated_datetime": now,
            "idempotency_key": key, "published": False,
        }
        self.store.insert(task)
        payload = {"task_id": task["task_id"], "guest_id": guest_id, "request_text": body.request_text, **task["options"]}
        envelope = make_envelope(EVENT_TYPE, "ai_task", task["task_id"], payload, actor_id=guest_id,
                                 idempotency_key=f"{EVENT_TYPE}-{task['task_id']}", trace_id=task["trace_id"])
        try:
            self.publisher.publish(get_registry().topic_for_event_type(EVENT_TYPE), envelope)
        except ApiError as exc:
            self._step(task, "FAILED", started, exc.code)
            raise
        self.store.mark_published(task["task_id"])
        self._step(task, "PUBLISHED", started)
        return {"task_id": task["task_id"], "trace_id": task["trace_id"], "state": "WAITING",
                "stream_url": f"/ai/tasks/{task['task_id']}/stream"}

    def _step(self, task: dict[str, Any], status: str, started: float, error: str | None = None) -> None:
        self.steps.log(trace_id=task["trace_id"], event_type=EVENT_TYPE, status=status, error=error,
                       latency_ms=(time.perf_counter() - started) * 1000, source="ai/requests")
