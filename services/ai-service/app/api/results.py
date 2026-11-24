"""GET /ai/results/{task_id} and GET /ai/tasks/{task_id}/messages (docs/api-specification.md 8)."""
from __future__ import annotations

from typing import Annotated

from api_contract import ApiError, ErrorCode, ok
from fastapi import APIRouter, Depends, Query, Request

from ..domain.security import Caller
from ..domain.stream import results_view, wire
from ..store.tasks import TaskStore
from .deps import get_guest, get_tasks, owned_task
from .tasks import TaskId

router = APIRouter(tags=["ai"])


def stored(tasks: TaskStore, task_id: str, round: int | None = None) -> list:
    try:
        return tasks.messages(task_id, round)
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Message store unavailable") from exc


@router.get("/ai/results/{task_id}")
def get_results(task_id: TaskId, request: Request, guest: Annotated[Caller, Depends(get_guest)],
                tasks: Annotated[TaskStore, Depends(get_tasks)]):
    owned_task(tasks, task_id, guest.sub)
    return ok(request, results_view(stored(tasks, task_id)))


@router.get("/ai/tasks/{task_id}/messages")
def get_messages(task_id: TaskId, request: Request, guest: Annotated[Caller, Depends(get_guest)],
                 tasks: Annotated[TaskStore, Depends(get_tasks)], round: Annotated[int | None, Query(ge=0, le=2)] = None):
    owned_task(tasks, task_id, guest.sub)
    messages = [wire(r) for r in stored(tasks, task_id, round)]
    return ok(request, {"task_id": task_id, "count": len(messages), "messages": messages})
