"""POST /events/ingest: a visitor's event (property.viewed) or, for tests, a ready-made envelope."""
from __future__ import annotations

from typing import Annotated

from api_contract import ok
from fastapi import APIRouter, Depends, Request

from ..domain.ingest import IngestService
from ..domain.security import Caller
from ..models.ingest import IngestRequest
from .deps import get_optional_caller, get_service, trace_id_of

router = APIRouter(tags=["events"])


@router.post("/events/ingest", status_code=202)
def ingest_event(
    body: IngestRequest,
    request: Request,
    caller: Annotated[Caller | None, Depends(get_optional_caller)],
    service: Annotated[IngestService, Depends(get_service)],
):
    topic, trace_id = service.ingest(caller, body, trace_id_of(request))
    return ok(request, {"published": True, "topic": topic, "trace_id": trace_id})
