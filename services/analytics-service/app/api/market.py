from __future__ import annotations

import asyncio
from typing import Annotated, Literal

from api_contract import ApiError, ErrorCode, get_trace_id, ok
from fastapi import APIRouter, Depends, Query, Request

from ..domain.market import MARKET_EVENT_TYPES, funnel, geo, geo_by_property, top_properties
from ..domain.security import Caller
from .deps import get_caller

router = APIRouter(tags=["market"])
Days = Annotated[int, Query(ge=1, le=90)]
Identity = Annotated[Caller, Depends(get_caller)]
Id = Annotated[str | None, Query(min_length=3, max_length=64)]


async def _events(request: Request) -> list[dict]:
    try:
        async with asyncio.timeout(3):
            return await asyncio.to_thread(request.app.state.store.market_events, MARKET_EVENT_TYPES)
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Analytics event store unavailable") from exc


async def _listings(request: Request, property_ids: list[str]) -> dict:
    try:
        return await request.app.state.properties.listings(property_ids, get_trace_id(request))
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Property details unavailable; retry") from exc


@router.get("/analytics/properties/top")
async def get_top_properties(
    request: Request,
    _caller: Identity,
    metric: Literal["views", "bookings", "revenue"],
    city: Annotated[str | None, Query(min_length=1, max_length=80)] = None,
    days: Days = 30,
    limit: Annotated[int, Query(ge=1, le=50)] = 10,
):
    events = await _events(request)
    rows = top_properties(events, metric, request.app.state.clock(), days, city, limit)
    listings = await _listings(request, [row["property_id"] for row in rows])
    return ok(request, [
        {"property_id": row["property_id"], "title": (listings.get(row["property_id"]) or {}).get("title"),
         "value": row["value"]}
        for row in rows
    ])


@router.get("/analytics/funnel")
async def get_funnel(request: Request, _caller: Identity, host_id: Id = None, property_id: Id = None, days: Days = 30):
    events = await _events(request)
    return ok(request, funnel(events, request.app.state.clock(), days, host_id, property_id))


@router.get("/analytics/geo")
async def get_geo(request: Request, _caller: Identity, metric: Literal["views", "bookings"], days: Days = 30):
    events = await _events(request)
    per_property = geo_by_property(events, metric, request.app.state.clock(), days)
    listings = await _listings(request, list(per_property))
    return ok(request, geo(per_property, listings))
