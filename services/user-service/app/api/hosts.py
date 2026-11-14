"""Host routes. Handlers only parse the request, call the domain and shape the response (no SQL)."""
from __future__ import annotations

from typing import Annotated

from api_contract import ok
from fastapi import APIRouter, Depends, Request

from ..domain.security import Claims
from ..domain.users import UserService
from ..models.host import HostCreate, HostRef, HostUpdate
from .deps import get_claims, get_service

router = APIRouter(tags=["hosts"])


@router.post("/hosts/create", status_code=201)
def create_host(body: HostCreate, request: Request, service: Annotated[UserService, Depends(get_service)]):
    return ok(request, service.register_host(body).to_response())


@router.post("/hosts/get")
def get_host(
    body: HostRef,
    request: Request,
    claims: Annotated[Claims, Depends(get_claims)],
    service: Annotated[UserService, Depends(get_service)],
):
    return ok(request, service.get_host(claims, body.host_id))


@router.post("/hosts/update")
def update_host(
    body: HostUpdate,
    request: Request,
    claims: Annotated[Claims, Depends(get_claims)],
    service: Annotated[UserService, Depends(get_service)],
):
    return ok(request, service.update_host(claims, body))
