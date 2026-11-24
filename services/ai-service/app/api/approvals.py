"""POST /ai/tasks/{task_id}/approve and /reject (docs/api-specification.md 8)."""
from __future__ import annotations

from typing import Annotated

from api_contract import ok
from fastapi import APIRouter, Depends, Request

from ..domain.approvals import ApprovalService
from ..domain.security import Caller
from ..models.approvals import ApproveRequest, RejectRequest
from ..store.tasks import TaskStore
from .deps import get_guest, get_tasks, idempotency_key, owned_task
from .tasks import TaskId

router = APIRouter(tags=["ai"])


def get_approvals(request: Request) -> ApprovalService:
    return request.app.state.approvals


@router.post("/ai/tasks/{task_id}/approve")
def approve(task_id: TaskId, body: ApproveRequest, request: Request, guest: Annotated[Caller, Depends(get_guest)],
            key: Annotated[str, Depends(idempotency_key)], tasks: Annotated[TaskStore, Depends(get_tasks)],
            service: Annotated[ApprovalService, Depends(get_approvals)]):
    task = owned_task(tasks, task_id, guest.sub)
    return ok(request, service.decide(task, key, "approve", body.model_dump(exclude_none=True)))


@router.post("/ai/tasks/{task_id}/reject")
def reject(task_id: TaskId, body: RejectRequest, request: Request, guest: Annotated[Caller, Depends(get_guest)],
           key: Annotated[str, Depends(idempotency_key)], tasks: Annotated[TaskStore, Depends(get_tasks)],
           service: Annotated[ApprovalService, Depends(get_approvals)]):
    task = owned_task(tasks, task_id, guest.sub)
    return ok(request, service.decide(task, key, "reject", body.model_dump(exclude_none=True)))
