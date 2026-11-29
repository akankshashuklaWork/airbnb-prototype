from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Protocol

import httpx
from platform_kit import PermanentError, TransientError

from .service_token import make_service_token


class AvailabilityVerifier(Protocol):
    def is_available(self, property_id: str, check_in: date, check_out: date) -> bool: ...


class HttpAvailabilityVerifier:
    def __init__(
        self,
        base_url: str,
        secret: str,
        *,
        timeout: float = 3.0,
        client: httpx.Client | None = None,
        service_token: Callable[[], str] | None = None,
    ):
        self.client = client or httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)
        self.service_token = service_token or (lambda: make_service_token(secret))

    def is_available(self, property_id: str, check_in: date, check_out: date) -> bool:
        try:
            response = self.client.post(
                "/properties/availability",
                headers={"Authorization": f"Bearer {self.service_token()}"},
                json={
                    "action": "QUERY",
                    "property_id": property_id,
                    "start_date": check_in.isoformat(),
                    "end_date": check_out.isoformat(),
                },
            )
        except httpx.TransportError as exc:
            raise TransientError(f"property-service unavailable: {type(exc).__name__}") from exc
        if response.status_code == 404:
            return False
        if response.status_code >= 500 or response.status_code == 429:
            raise TransientError(f"property-service answered {response.status_code}")
        if response.status_code != 200:
            raise PermanentError(f"property-service refused availability query: {response.status_code}")
        try:
            available = response.json()["data"]["is_available"]
        except (ValueError, KeyError, TypeError) as exc:
            raise PermanentError("property-service returned an unreadable availability result") from exc
        if not isinstance(available, bool):
            raise PermanentError("property-service is_available must be a boolean")
        return available
