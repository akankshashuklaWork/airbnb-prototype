"""POST /ai/requests (docs/api-specification.md 8)."""
from __future__ import annotations

from typing import Annotated

from api_contract import ok
from fastapi import APIRouter, Depends, Request

from ..domain.requests import RequestService
from ..domain.security import Caller
from ..models.requests import AIRequest
from .deps import get_guest, get_requests, idempotency_key

router = APIRouter(tags=["ai"])


@router.post("/ai/requests", status_code=202)
def create_request(
    body: AIRequest,
    request: Request,
    guest: Annotated[Caller, Depends(get_guest)],
    key: Annotated[str, Depends(idempotency_key)],
    service: Annotated[RequestService, Depends(get_requests)],
):
    return ok(request, service.submit(guest.sub, key, body))
