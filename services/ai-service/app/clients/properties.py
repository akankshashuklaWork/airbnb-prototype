from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any, Protocol

import httpx
from platform_kit import PermanentError, TransientError

from .availability import HttpAvailabilityVerifier


class PropertyLookup(Protocol):
    def get(self, property_id: str) -> dict[str, Any] | None: ...

    def is_available(self, property_id: str, check_in: date, check_out: date) -> bool: ...


class HttpPropertyLookup:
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
        self.availability = HttpAvailabilityVerifier(
            base_url, secret, timeout=timeout, client=self.client, service_token=service_token
        )

    def get(self, property_id: str) -> dict[str, Any] | None:
        try:
            response = self.client.post("/properties/get", json={"property_id": property_id})
        except httpx.TransportError as exc:
            raise TransientError(f"property-service unavailable: {type(exc).__name__}") from exc
        if response.status_code in {404, 422}:
            return None
        if response.status_code >= 500 or response.status_code == 429:
            raise TransientError(f"property-service answered {response.status_code}")
        if response.status_code != 200:
            raise PermanentError(f"property-service refused the property lookup: {response.status_code}")
        try:
            data = response.json()["data"]
        except (ValueError, KeyError, TypeError) as exc:
            raise PermanentError("property-service returned an unreadable property") from exc
        if not isinstance(data, dict) or data.get("property_id") != property_id:
            raise PermanentError("property-service returned a different property")
        return data

    def is_available(self, property_id: str, check_in: date, check_out: date) -> bool:
        return self.availability.is_available(property_id, check_in, check_out)
