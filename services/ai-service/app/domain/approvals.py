"""Approve, edit or reject the chair's recommendation (REQ-AI-15). One decision per task; the first one wins."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime
from typing import Any

from api_contract import ApiError, ErrorCode
from event_contracts import get_registry, make_envelope
from platform_kit.steplog import StepLogger

from ..events.publisher import EventPublisher
from ..store.approvals import ApprovalStore
from ..store.tasks import TaskStore

EVENT_TYPE = "ai.results.approval"


def conflict(message: str) -> ApiError:
    return ApiError.conflict(ErrorCode.INVALID_STATE_TRANSITION, message)


class ApprovalService:
    def __init__(self, publisher: EventPublisher, tasks: TaskStore, approvals: ApprovalStore, steps: StepLogger):
        self.publisher, self.tasks, self.approvals, self.steps = publisher, tasks, approvals, steps

    def decide(self, task: dict[str, Any], key: str, kind: str, body: dict[str, Any]) -> dict[str, Any]:
        fp = hashlib.sha256(json.dumps([kind, body], sort_keys=True).encode()).hexdigest()
        approval = self.approvals.get(task["task_id"])
        if approval is None:
            approval = self.approvals.claim(self._new(task, key, kind, body, fp))
        if approval["idempotency_key"] != key:
            raise conflict("This recommendation has already been decided")
        if approval["fingerprint"] != fp:
            message = "This Idempotency-Key was used with a different decision"
            raise ApiError.conflict(ErrorCode.IDEMPOTENCY_KEY_REUSED, message)
        if not approval["published"]:  # first try, or an earlier try hit a bus outage: the envelope key is fixed per task
            self._publish(task, approval)
        return {"approval_id": approval["approval_id"], "decision": approval["decision"]}

    def _new(self, task: dict[str, Any], key: str, kind: str, body: dict[str, Any], fp: str) -> dict[str, Any]:
        if task["state"] != "AWAITING_APPROVAL":
            raise conflict(f"The task is {task['state']}, not AWAITING_APPROVAL")
        finals = [m for m in self.tasks.messages(task["task_id"]) if m["event_type"] == "ai.results.final"]
        recommended = finals[-1]["payload"].get("recommended_property_id") if finals else None
        if recommended is None:
            raise conflict("There is no recommendation to decide on")
        decision = "REJECTED" if kind == "reject" else "EDITED" if body.get("edited_text") else "APPROVED_AS_IS"
        return {"approval_id": f"approval-{uuid.uuid4()}", "task_id": task["task_id"], "trace_id": task["trace_id"],
                "guest_id": task["guest_id"], "decision": decision, "recommended_property_id": recommended,
                "fields": body, "idempotency_key": key, "fingerprint": fp, "published": False,
                "created_datetime": datetime.now(UTC)}

    def _publish(self, task: dict[str, Any], a: dict[str, Any]) -> None:
        f = a["fields"]
        payload = {"task_id": a["task_id"], "approval_id": a["approval_id"], "decision": a["decision"],
                   "recommended_property_id": a["recommended_property_id"], "decided_by": a["guest_id"],
                   **({"edited_text": f["edited_text"]} if f.get("edited_text") else {}),
                   **({"reason_category": f["reason_category"]} if f.get("reason_category") else {}),
                   **({"reason": f.get("reason") or f.get("note")} if f.get("reason") or f.get("note") else {})}
        envelope = make_envelope(EVENT_TYPE, "ai_task", a["task_id"], payload, actor_id=a["guest_id"],
                                 idempotency_key=f"{EVENT_TYPE}-{a['task_id']}", trace_id=a["trace_id"])
        try:
            self.publisher.publish(get_registry().topic_for_event_type(EVENT_TYPE), envelope)
        except ApiError as exc:
            self.steps.log(trace_id=a["trace_id"], event_type=EVENT_TYPE, status="FAILED", error=exc.code,
                           source="ai/approvals")
            raise
        self.approvals.mark_published(a["approval_id"])
        self.steps.log(trace_id=a["trace_id"], event_type=EVENT_TYPE, status="PUBLISHED", source="ai/approvals")
