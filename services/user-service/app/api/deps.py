"""Shared route dependencies: the service object and the caller's identity from the Bearer token."""
from __future__ import annotations

from api_contract import ApiError
from fastapi import Request

from ..domain.security import Claims, decode_token
from ..domain.users import UserService


def get_service(request: Request) -> UserService:
    return request.app.state.service


def get_claims(request: Request) -> Claims:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ApiError.unauthenticated("Missing bearer token")
    return decode_token(request.app.state.service.settings, token.strip())
