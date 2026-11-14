"""Guest routes. Handlers only parse the request, call the domain and shape the response (no SQL)."""
from __future__ import annotations

from typing import Annotated

from api_contract import ok
from fastapi import APIRouter, Depends, Request

from ..domain.security import Claims
from ..domain.users import UserService
from ..models.guest import GuestCreate, GuestRef
from .deps import get_claims, get_service

router = APIRouter(tags=["guests"])


@router.post("/guests/create", status_code=201)
def create_guest(body: GuestCreate, request: Request, service: Annotated[UserService, Depends(get_service)]):
    return ok(request, service.register_guest(body).to_response())


@router.post("/guests/get")
def get_guest(
    body: GuestRef,
    request: Request,
    claims: Annotated[Claims, Depends(get_claims)],
    service: Annotated[UserService, Depends(get_service)],
):
    return ok(request, service.get_guest(claims, body.guest_id))
