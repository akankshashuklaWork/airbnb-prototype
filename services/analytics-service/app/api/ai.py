"""GET /analytics/ai: the AI dashboard numbers (REQ-ANL-07)."""
from __future__ import annotations

from typing import Annotated

from api_contract import ApiError, ErrorCode, ok
from fastapi import APIRouter, Depends, Query, Request

from ..domain.ai_stats import summarize_ai
from ..domain.security import Caller
from ..store.mongo import TraceStore
from .deps import get_caller, get_store

router = APIRouter(tags=["ai"])


@router.get("/analytics/ai")
def get_ai(request: Request, _caller: Annotated[Caller, Depends(get_caller)],
           store: Annotated[TraceStore, Depends(get_store)], days: Annotated[int, Query(ge=1, le=90)] = 7):
    try:
        messages, approvals, run = store.ai_window(request.app.state.clock(), days)
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "AI data store unavailable") from exc
    return ok(request, summarize_ai(messages, approvals, run, days))
