"""Listing, search, availability and saved routes (US-11/12/13/06). Handlers parse, call the domain, shape the reply."""
from __future__ import annotations

from typing import Annotated

from api_contract import get_trace_id, ok, paged
from fastapi import APIRouter, Depends, Request, Response

from ..domain.listings import ListingService
from ..domain.security import Claims
from ..models.availability import AvailabilityRequest
from ..models.property import PropertyCreate, PropertyRef, PropertyUpdate
from ..models.saved import SavedListRequest, SaveRequest
from ..models.search import FacetsRequest, SearchRequest
from .deps import get_claims, get_optional_claims, get_service

router = APIRouter(tags=["properties"])
Service = Annotated[ListingService, Depends(get_service)]
Caller = Annotated[Claims, Depends(get_claims)]
MaybeCaller = Annotated[Claims | None, Depends(get_optional_claims)]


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


@router.post("/properties/search")
def search_properties(body: SearchRequest, request: Request, response: Response, claims: MaybeCaller, service: Service):
    rows, total, meta = service.search(claims, body)
    response.headers["X-Cache"] = meta["cache"]
    return {**paged(request, rows, page=body.page, page_size=body.page_size, total=total), "meta": meta}


@router.post("/properties/facets")
def facets(body: FacetsRequest, request: Request, service: Service):
    return ok(request, service.facets(body))  # public: search suggestions and filter bounds


@router.post("/properties/availability")
def availability(body: AvailabilityRequest, request: Request, response: Response, claims: MaybeCaller):
    status, data = request.app.state.availability.handle(claims, body, get_trace_id(request))
    response.status_code = status  # BLOCK creates a block: 201; everything else 200
    return ok(request, data)


@router.post("/properties/save")
def save_property(body: SaveRequest, request: Request, claims: Caller):
    return ok(request, request.app.state.saved.save(claims, body, get_trace_id(request)))


@router.post("/properties/saved")
def saved_properties(body: SavedListRequest, request: Request, claims: Caller):
    rows, total = request.app.state.saved.list_saved(claims, body)
    return paged(request, rows, page=body.page, page_size=body.page_size, total=total)
