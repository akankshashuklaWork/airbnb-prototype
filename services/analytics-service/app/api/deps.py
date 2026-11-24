"""Route dependencies: the service object, the optional caller identity and the request's trace id."""
from __future__ import annotations

from api_contract import ApiError, get_trace_id
from fastapi import Request

from ..domain.ingest import IngestService
from ..domain.security import Caller, decode_token


def get_service(request: Request) -> IngestService:
    return request.app.state.ingest


def get_optional_caller(request: Request) -> Caller | None:
    """No token = an anonymous visitor. A token that is present but bad is a 401, never silently ignored."""
    header = request.headers.get("authorization")
    if header is None:
        return None
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ApiError.unauthenticated("Malformed Authorization header")
    return decode_token(request.app.state.settings, token.strip())


def trace_id_of(request: Request) -> str:
    return get_trace_id(request)


def get_caller(request: Request) -> Caller:
    caller = get_optional_caller(request)
    if caller is None:
        raise ApiError.unauthenticated()
    return caller


def get_store(request: Request):
    return request.app.state.store
