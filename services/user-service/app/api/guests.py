"""Guest routes. Handlers only parse the request, call the domain and shape the response (no SQL)."""
from __future__ import annotations

from typing import Annotated

from api_contract import ok, paged
from fastapi import APIRouter, Depends, Request

from ..domain.security import Claims
from ..domain.users import UserService
from ..models.guest import GuestCreate, GuestRef, GuestSearch, GuestUpdate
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


@router.post("/guests/update")
def update_guest(
    body: GuestUpdate,
    request: Request,
    claims: Annotated[Claims, Depends(get_claims)],
    service: Annotated[UserService, Depends(get_service)],
):
    return ok(request, service.update_guest(claims, body))


@router.post("/guests/delete")
def delete_guest(
    body: GuestRef,
    request: Request,
    claims: Annotated[Claims, Depends(get_claims)],
    service: Annotated[UserService, Depends(get_service)],
):
    return ok(request, service.delete_guest(claims, body.guest_id))


@router.post("/guests/search")
def search_guests(
    body: GuestSearch,
    request: Request,
    claims: Annotated[Claims, Depends(get_claims)],
    service: Annotated[UserService, Depends(get_service)],
):
    items, total = service.search_guests(claims, body)
    return paged(request, items, page=body.page, page_size=body.page_size, total=total)
