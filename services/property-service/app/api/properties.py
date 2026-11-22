"""Listing routes (US-11). Handlers only parse the request, call the domain and shape the response (no SQL)."""
from __future__ import annotations

from typing import Annotated

from api_contract import get_trace_id, ok
from fastapi import APIRouter, Depends, Request

from ..domain.listings import ListingService
from ..domain.security import Claims
from ..models.property import PropertyCreate, PropertyRef, PropertyUpdate
from .deps import get_claims, get_service

router = APIRouter(tags=["properties"])
Service = Annotated[ListingService, Depends(get_service)]
Caller = Annotated[Claims, Depends(get_claims)]


@router.post("/properties/create", status_code=201)
def create_property(body: PropertyCreate, request: Request, claims: Caller, service: Service):
    return ok(request, service.create(claims, body, get_trace_id(request)))


@router.post("/properties/get")
def get_property(body: PropertyRef, request: Request, service: Service):
    return ok(request, service.get(body.property_id))  # public: no token needed


@router.post("/properties/update")
def update_property(body: PropertyUpdate, request: Request, claims: Caller, service: Service):
    return ok(request, service.update(claims, body, get_trace_id(request)))


@router.post("/properties/delete")
def delete_property(body: PropertyRef, request: Request, claims: Caller, service: Service):
    return ok(request, service.delete(claims, body.property_id, get_trace_id(request)))
