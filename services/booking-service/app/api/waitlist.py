from __future__ import annotations

import re
from typing import Annotated

import pymysql
from api_contract import ApiError, ErrorCode, get_trace_id, ok
from fastapi import APIRouter, Depends, Header, Request, status

from ..domain.security import Claims
from ..domain.waitlist import WaitlistService
from ..models.waitlist import WaitlistEntryRequest, WaitlistJoinRequest, WaitlistPageRequest
from .deps import get_claims

router = APIRouter()
_IDEMPOTENCY_KEY = re.compile(r"^[A-Za-z0-9._:-]{8,100}$")


def get_waitlist(request: Request) -> WaitlistService:
    service = getattr(request.app.state, "waitlist", None)
    if service is None:
        raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Waitlist service is unavailable")
    return service


def _database_error(exc: pymysql.MySQLError) -> ApiError:
    return ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Waitlist database unavailable")


def _require_key(key: str | None) -> str:
    if key is None or not _IDEMPOTENCY_KEY.fullmatch(key):
        raise ApiError.unprocessable(
            ErrorCode.VALIDATION_ERROR,
            "Idempotency-Key header is required (8 to 100 letters, digits, . _ : -)",
        )
    return key


@router.post("/waitlist/join", status_code=status.HTTP_201_CREATED)
def join_waitlist(
    body: WaitlistJoinRequest,
    request: Request,
    claims: Annotated[Claims, Depends(get_claims)],
    service: Annotated[WaitlistService, Depends(get_waitlist)],
):
    try:
        entry = service.join(claims, body, get_trace_id(request))
    except pymysql.MySQLError as exc:
        raise _database_error(exc) from exc
    return ok(request, entry)


@router.post("/waitlist/leave")
def leave_waitlist(
    body: WaitlistEntryRequest,
    request: Request,
    claims: Annotated[Claims, Depends(get_claims)],
    service: Annotated[WaitlistService, Depends(get_waitlist)],
):
    try:
        entry = service.leave(claims, body.waitlist_id)
    except pymysql.MySQLError as exc:
        raise _database_error(exc) from exc
    return ok(request, entry)


@router.post("/waitlist/byGuest")
def waitlist_by_guest(
    body: WaitlistPageRequest,
    request: Request,
    claims: Annotated[Claims, Depends(get_claims)],
    service: Annotated[WaitlistService, Depends(get_waitlist)],
):
    try:
        result = service.by_guest(claims, body.page, body.page_size)
    except pymysql.MySQLError as exc:
        raise _database_error(exc) from exc
    return ok(request, result)


@router.post("/waitlist/accept", status_code=status.HTTP_202_ACCEPTED)
def accept_offer(
    body: WaitlistEntryRequest,
    request: Request,
    claims: Annotated[Claims, Depends(get_claims)],
    service: Annotated[WaitlistService, Depends(get_waitlist)],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key")] = None,
):
    key = _require_key(idempotency_key)
    try:
        result = service.accept(claims, body.waitlist_id, key, get_trace_id(request))
    except pymysql.MySQLError as exc:
        raise _database_error(exc) from exc
    return ok(request, result)
