"""Self-only dashboards. Authorization happens before either upstream or event-log access."""
from __future__ import annotations

import asyncio
from typing import Annotated

from api_contract import ApiError, ErrorCode, get_trace_id, ok
from fastapi import APIRouter, Depends, Query, Request

from ..domain.dashboards import guest_dashboard, host_dashboard
from ..domain.security import Caller
from .deps import get_caller

router = APIRouter(tags=["dashboards"])
Days = Annotated[int, Query(ge=1, le=90)]
Owner = Annotated[str, Query(min_length=3, max_length=64)]
Identity = Annotated[Caller, Depends(get_caller)]


def _authorize(request: Request, caller: Caller, owner: str, role: str) -> str:
    if caller.role != role or caller.sub != owner:
        raise ApiError.forbidden("You can only read your own dashboard", ErrorCode.NOT_OWNER)
    # get_caller already verified this exact bearer token, including its signature and expiry.
    return request.headers["authorization"].partition(" ")[2].strip()


@router.get("/analytics/guest/dashboard")
async def guest(request: Request, caller: Identity, guest_id: Owner, days: Days = 30):
    token = _authorize(request, caller, guest_id, "guest")
    now = request.app.state.clock()
    try:
        async with asyncio.timeout(3):
            bookings = await request.app.state.snapshots.guest(guest_id, token, get_trace_id(request))
            events = await asyncio.to_thread(request.app.state.store.dashboard_events, guest_id, "guest", [], now)
            result = await asyncio.to_thread(guest_dashboard, guest_id, bookings, events, now, days)
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Guest dashboard data unavailable; retry") from exc
    return ok(request, result)


@router.get("/analytics/host/dashboard")
async def host(request: Request, caller: Identity, host_id: Owner, days: Days = 30):
    token = _authorize(request, caller, host_id, "host")
    now = request.app.state.clock()
    try:
        async with asyncio.timeout(3):
            properties, bookings = await request.app.state.snapshots.host(host_id, token, get_trace_id(request))
            events = await asyncio.to_thread(request.app.state.store.dashboard_events, host_id, "host",
                                             [p["property_id"] for p in properties], now)
            result = await asyncio.to_thread(host_dashboard, host_id, properties, bookings, events, now, days)
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Host dashboard data unavailable; retry") from exc
    return ok(request, result)
