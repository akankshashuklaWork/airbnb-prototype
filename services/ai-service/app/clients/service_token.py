from __future__ import annotations

import time

import jwt


def make_service_token(secret: str, *, subject: str = "svc-ai-service", ttl_seconds: int = 300) -> str:
    now = int(time.time())
    return jwt.encode({"sub": subject, "role": "service", "iat": now, "exp": now + ttl_seconds},
                      secret, algorithm="HS256")
