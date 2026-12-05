"""Read routes for reservations. Handlers only parse, call the domain and shape the response (no SQL here)."""

from __future__ import annotations

from typing import Annotated

from api_contract import get_trace_id, ok, paged
from fastapi import APIRouter, Depends, Request

from ..domain.queries import ReservationQueries
from ..domain.security import Claims
from ..models.query import BookingRef, ByGuestRequest, ByHostRequest, ByPropertyRequest
from .deps import get_claims

router = APIRouter(tags=["reservations"])


def get_queries(request: Request) -> ReservationQueries:
    return request.app.state.queries


Queries = Annotated[ReservationQueries, Depends(get_queries)]
Caller = Annotated[Claims, Depends(get_claims)]


@router.post("/bookings/get")
def get_booking(body: BookingRef, request: Request, claims: Caller, queries: Queries):
    return ok(request, queries.get(claims, body.reservation_id))


@router.post("/bookings/byGuest")
def bookings_by_guest(body: ByGuestRequest, request: Request, claims: Caller, queries: Queries):
    items, total = queries.by_guest(claims, body, get_trace_id(request))
    return paged(request, items, page=body.page, page_size=body.page_size, total=total)


@router.post("/bookings/byHost")
def bookings_by_host(body: ByHostRequest, request: Request, claims: Caller, queries: Queries):
    items, total = queries.by_host(claims, body)
    return paged(request, items, page=body.page, page_size=body.page_size, total=total)


@router.post("/bookings/byProperty")
def bookings_by_property(body: ByPropertyRequest, request: Request, claims: Caller, queries: Queries):
    items, total = queries.by_property(claims, body)
    return paged(request, items, page=body.page, page_size=body.page_size, total=total)
