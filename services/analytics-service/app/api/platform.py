"""GET /analytics/platform: the platform dashboard numbers (REQ-ANL-06)."""
from __future__ import annotations

from typing import Annotated

from api_contract import ApiError, ErrorCode, ok
from fastapi import APIRouter, Depends, Query, Request

from ..domain.platform import summarize
from ..domain.security import Caller
from ..store.mongo import TraceStore
from .deps import get_caller, get_store

router = APIRouter(tags=["platform"])


@router.get("/analytics/platform")
def get_platform(
    request: Request,
    _caller: Annotated[Caller, Depends(get_caller)],
    store: Annotated[TraceStore, Depends(get_store)],
    minutes: Annotated[int, Query(ge=1, le=1440)] = 60,
):
    now = request.app.state.clock()
    try:
        events, steps = store.window(now, minutes)
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Platform data store unavailable") from exc
    data = summarize(events, steps, now, minutes)
    try:  # the broker numbers are all-or-nothing: null (never a made-up 0) when Kafka cannot be read
        kafka = request.app.state.kafka_stats.snapshot()
        data |= {"consumer_lag": kafka["consumer_lag"], "dlq_count": kafka["dlq_count"], "kafka_available": True}
    except Exception:
        data |= {"consumer_lag": None, "dlq_count": None, "kafka_available": False}
    return ok(request, data)
