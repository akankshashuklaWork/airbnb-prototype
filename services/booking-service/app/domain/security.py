"""Verifies tokens issued by user-service (HS256, shared JWT_SECRET, ADR-011). This service never issues tokens."""
from __future__ import annotations

from dataclasses import dataclass

import jwt
from api_contract import ApiError, ErrorCode

ALGORITHM = "HS256"


@dataclass(frozen=True)
class Claims:
    sub: str  # e.g. "guest-<uuid>"
    role: str  # "guest" | "host" | "service"


def decode_token(secret: str, token: str) -> Claims:
    try:
        data = jwt.decode(token, secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub", "role"]})
    except jwt.ExpiredSignatureError as exc:
        raise ApiError.unauthenticated("Token has expired", ErrorCode.TOKEN_EXPIRED) from exc
    except jwt.PyJWTError as exc:
        raise ApiError.unauthenticated("Invalid token") from exc
    return Claims(sub=str(data["sub"]), role=str(data["role"]))
