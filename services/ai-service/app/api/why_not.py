from __future__ import annotations

from datetime import date
from typing import Annotated, Any

from api_contract import ApiError, ErrorCode, ok
from fastapi import APIRouter, Depends, Path, Request
from platform_kit import PermanentError, TransientError

from ..domain.security import Caller
from ..domain.why_not import WhyNotError, why_not, why_not_outside_pool
from ..store.tasks import TaskStore
from .deps import get_guest, get_tasks, owned_task
from .results import stored
from .tasks import TaskId

router = APIRouter(tags=["ai"])
PropertyId = Annotated[str, Path(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")]


def _stay_dates(requirements: dict[str, Any]) -> tuple[date, date] | None:
    check_in, check_out = requirements.get("check_in"), requirements.get("check_out")
    if not isinstance(check_in, str) or not isinstance(check_out, str):
        return None
    try:
        start, end = date.fromisoformat(check_in), date.fromisoformat(check_out)
    except ValueError:
        return None
    return (start, end) if end > start else None


def _outside_pool(request: Request, task: dict[str, Any], pool: dict[str, Any], rows: list, property_id: str):
    lookup = getattr(request.app.state, "property_lookup", None)
    if lookup is None:
        raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Property lookup is not available")
    try:
        listing = lookup.get(property_id)
        if listing is None:
            raise ApiError.not_found(ErrorCode.PROPERTY_NOT_FOUND, "Unknown property", {"property_id": property_id})
        dates = _stay_dates(pool["requirements"])
        available = lookup.is_available(property_id, dates[0], dates[1]) if dates else None
    except (TransientError, PermanentError) as exc:
        raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "property-service is unavailable") from exc
    return why_not_outside_pool(task, pool, rows, listing, available)


@router.get("/ai/tasks/{task_id}/why-not/{property_id}")
def get_why_not(
    task_id: TaskId,
    property_id: PropertyId,
    request: Request,
    guest: Annotated[Caller, Depends(get_guest)],
    tasks: Annotated[TaskStore, Depends(get_tasks)],
):
    task = owned_task(tasks, task_id, guest.sub)
    rows = stored(tasks, task_id)
    if not any(row.get("event_type") == "ai.results.final" for row in rows):
        raise ApiError.conflict(ErrorCode.RESULT_NOT_READY, "The debate has not produced a result yet")
    data = getattr(request.app.state, "debate_data", None)
    if data is None:
        raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Debate data is not available")
    pool_id = task.get("pool_id") or f"pool-{task_id}"
    try:
        pool = data.get_pool(pool_id)
        property_ids = [item["property_id"] for item in (pool or {}).get("properties", [])]
        features = {row["property_id"]: row for row in data.get_features(property_ids)} if pool else {}
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Debate data store unavailable") from exc
    if pool is None:
        raise ApiError.conflict(ErrorCode.RESULT_NOT_READY, "The candidate pool for this request is not stored")
    try:
        if property_id in property_ids:
            result = why_not(task, pool, rows, features, property_id)
        else:
            result = _outside_pool(request, task, pool, rows, property_id)
    except WhyNotError as exc:
        if exc.code == "RESULT_NOT_READY":
            raise ApiError.conflict(ErrorCode.RESULT_NOT_READY, str(exc)) from exc
        raise ApiError(500, ErrorCode.INTERNAL_ERROR, str(exc)) from exc
    return ok(request, result)
