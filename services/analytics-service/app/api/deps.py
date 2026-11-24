"""Route dependencies: the service object and the request's trace id."""
from __future__ import annotations

from api_contract import get_trace_id
from fastapi import Request

from ..domain.ingest import IngestService


def get_service(request: Request) -> IngestService:
    return request.app.state.ingest


def trace_id_of(request: Request) -> str:
    return get_trace_id(request)
