"""Password hashing (bcrypt) and signed tokens (HS256 JWT) — ADR-011. Pure functions, no web or database code."""
from __future__ import annotations

import time
from dataclasses import dataclass

import bcrypt
import jwt
from api_contract import ApiError, ErrorCode

from ..config import Settings

ALGORITHM = "HS256"


@dataclass(frozen=True)
class Claims:
    sub: str  # e.g. "guest-<uuid>"
    role: str  # "guest" | "host" | "service"


def hash_password(password: str, rounds: int) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=rounds)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("ascii"))
    except ValueError:  # malformed stored hash
        return False


def issue_token(settings: Settings, user_id: str, role: str, now: float | None = None) -> str:
    issued = int(now if now is not None else time.time())
    claims = {"sub": user_id, "role": role, "iat": issued, "exp": issued + settings.jwt_ttl_seconds}
    return jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)


def decode_token(settings: Settings, token: str) -> Claims:
    try:
        data = jwt.decode(token, settings.jwt_secret, algorithms=[ALGORITHM], options={"require": ["exp", "sub", "role"]})
    except jwt.ExpiredSignatureError as exc:
        raise ApiError.unauthenticated("Token has expired", ErrorCode.TOKEN_EXPIRED) from exc
    except jwt.PyJWTError as exc:
        raise ApiError.unauthenticated("Invalid token") from exc
    return Claims(sub=str(data["sub"]), role=str(data["role"]))
