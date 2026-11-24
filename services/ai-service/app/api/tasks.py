"""POST /ai/requests and GET /ai/tasks/{task_id} (docs/api-specification.md 8)."""
from __future__ import annotations

from typing import Annotated

from api_contract import ApiError, ErrorCode, ok
from fastapi import APIRouter, Depends, Path, Request

from ..domain.requests import RequestService, task_view
from ..domain.security import Caller
from ..models.requests import AIRequest
from ..store.tasks import TaskStore
from .deps import get_guest, get_requests, get_tasks, idempotency_key

router = APIRouter(tags=["ai"])
TaskId = Annotated[str, Path(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")]


@router.post("/ai/requests", status_code=202)
def create_request(
    body: AIRequest,
    request: Request,
    guest: Annotated[Caller, Depends(get_guest)],
    key: Annotated[str, Depends(idempotency_key)],
    service: Annotated[RequestService, Depends(get_requests)],
):
    return ok(request, service.submit(guest.sub, key, body))


@router.get("/ai/tasks/{task_id}")
def get_task(
    task_id: TaskId,
    request: Request,
    guest: Annotated[Caller, Depends(get_guest)],
    tasks: Annotated[TaskStore, Depends(get_tasks)],
):
    try:
        task = tasks.get(task_id)
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Task store unavailable") from exc
    if task is None:
        raise ApiError.not_found(ErrorCode.TASK_NOT_FOUND, "Unknown task")
    if task["guest_id"] != guest.sub:
        raise ApiError.forbidden("This task belongs to another guest", ErrorCode.NOT_OWNER)
    return ok(request, task_view(task))
