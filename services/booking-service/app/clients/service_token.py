"""The token booking-service uses when it calls property-service as a service (ADR-011: role=service, shared secret)."""

from __future__ import annotations

import time

import jwt

ALGORITHM = "HS256"


def make_service_token(secret: str, *, subject: str = "svc-booking-service", ttl_seconds: int = 300) -> str:
    now = int(time.time())
    return jwt.encode({"sub": subject, "role": "service", "iat": now, "exp": now + ttl_seconds}, secret, algorithm=ALGORITHM)
