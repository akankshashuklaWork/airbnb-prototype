"""GET /analytics/trace/{trace_id}: everything recorded for one trace, in time order (R-8.7)."""
from __future__ import annotations

from typing import Annotated

from api_contract import ApiError, ErrorCode, ok
from fastapi import APIRouter, Depends, Path, Request

from ..domain.security import Caller
from ..store.mongo import TraceStore
from .deps import get_caller, get_store

router = APIRouter(tags=["trace"])
TraceId = Annotated[str, Path(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")]


@router.get("/analytics/trace/{trace_id}")
def get_trace(
    trace_id: TraceId,
    request: Request,
    _caller: Annotated[Caller, Depends(get_caller)],
    store: Annotated[TraceStore, Depends(get_store)],
):
    try:
        timeline = store.timeline(trace_id)
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Trace store unavailable") from exc
    return ok(request, {"trace_id": trace_id, "count": len(timeline), "timeline": timeline})
