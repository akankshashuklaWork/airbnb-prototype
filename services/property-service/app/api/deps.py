"""Shared route dependencies: the service object and the caller's identity from the Bearer token."""
from __future__ import annotations

from api_contract import ApiError
from fastapi import Request

from ..domain.listings import ListingService
from ..domain.security import Claims, decode_token


def get_service(request: Request) -> ListingService:
    return request.app.state.service


def get_claims(request: Request) -> Claims:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ApiError.unauthenticated("Missing bearer token")
    return decode_token(request.app.state.settings.jwt_secret, token.strip())
