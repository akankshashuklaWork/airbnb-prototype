from dataclasses import dataclass

import jwt
from api_contract import ApiError, ErrorCode
from fastapi import Request


@dataclass(frozen=True)
class Caller:
    sub: str
    role: str


def caller(request: Request) -> Caller:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ApiError.unauthenticated()
    try:
        data = jwt.decode(
            token.strip(),
            request.app.state.settings.jwt_secret,
            algorithms=["HS256"],
            options={"require": ["sub", "role", "exp"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise ApiError.unauthenticated("Token has expired", ErrorCode.TOKEN_EXPIRED) from exc
    except jwt.PyJWTError as exc:
        raise ApiError.unauthenticated("Invalid token") from exc
    role, sub = data["role"], data["sub"]
    if role not in ("guest", "host") or not isinstance(sub, str) or not sub.startswith(role + "-"):
        raise ApiError.forbidden("Messaging requires a guest or host account")
    return Caller(sub, role)
