"""Host action routes: approve and decline. Handlers only parse, call the domain and shape the response."""

from __future__ import annotations

from typing import Annotated

from api_contract import ok
from fastapi import APIRouter, Depends, Header, Request

from ..domain.actions import BookingActions
from ..domain.security import Claims
from ..models.actions import ApproveRequest, CancelRequest, DeclineRequest
from .deps import get_claims

router = APIRouter(tags=["host actions"])


def get_actions(request: Request) -> BookingActions:
    return request.app.state.actions


Actions = Annotated[BookingActions, Depends(get_actions)]
Caller = Annotated[Claims, Depends(get_claims)]
IdemKey = Annotated[str | None, Header(alias="Idempotency-Key")]


@router.post("/bookings/approve")
def approve_booking(
    body: ApproveRequest, request: Request, claims: Caller, actions: Actions, idempotency_key: IdemKey = None
):
    return ok(request, actions.approve(claims, body.reservation_id, body.expected_row_version, idempotency_key))


@router.post("/bookings/decline")
def decline_booking(
    body: DeclineRequest, request: Request, claims: Caller, actions: Actions, idempotency_key: IdemKey = None
):
    return ok(request, actions.decline(claims, body.reservation_id, body.reason, idempotency_key))


@router.post("/bookings/cancel")
def cancel_booking(body: CancelRequest, request: Request, claims: Caller, actions: Actions, idempotency_key: IdemKey = None):
    return ok(request, actions.cancel(claims, body.reservation_id, body.reason, idempotency_key))
