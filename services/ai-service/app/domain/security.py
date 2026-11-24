"""Verifies the bearer token issued by user-service (ADR-011: HS256, shared secret). Never issues tokens."""
from __future__ import annotations

from dataclasses import dataclass

import jwt
from api_contract import ApiError, ErrorCode

from ..config import Settings


@dataclass(frozen=True)
class Caller:
    sub: str  # "guest-<uuid>" | "host-<uuid>" | a service id
    role: str  # "guest" | "host" | "service"


def decode_token(settings: Settings, token: str) -> Caller:
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"], options={"require": ["exp", "sub", "role"]})
    except jwt.ExpiredSignatureError as exc:
        raise ApiError.unauthenticated("Token has expired", ErrorCode.TOKEN_EXPIRED) from exc
    except jwt.PyJWTError as exc:
        raise ApiError.unauthenticated("Invalid token") from exc
    return Caller(sub=str(data["sub"]), role=str(data["role"]))
