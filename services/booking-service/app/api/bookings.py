"""Booking routes. Handlers only parse the request, call the domain and shape the response (no SQL, no Kafka here)."""
from __future__ import annotations

from typing import Annotated

from api_contract import ok
from api_contract.trace import get_trace_id
from fastapi import APIRouter, Depends, Header, Request

from ..domain.bookings import BookingService
from ..domain.security import Claims
from ..models.booking import BookingRequest
from .deps import get_claims, get_service

router = APIRouter(tags=["bookings"])


@router.post("/bookings/request", status_code=202)
def request_booking(
    body: BookingRequest,
    request: Request,
    claims: Annotated[Claims, Depends(get_claims)],
    service: Annotated[BookingService, Depends(get_service)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    return ok(request, service.request_booking(claims, idempotency_key, body, get_trace_id(request)))
