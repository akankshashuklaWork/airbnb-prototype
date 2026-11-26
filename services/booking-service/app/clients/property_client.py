"""The worker's view of property-service over HTTP (architecture.md: a synchronous REST call inside the consumer).

The worker needs a definite yes or no from the owner of the data, so it asks. What counts as what:

* an answer, including "404 no such property"  -> a business fact, the worker decides what to do with it;
* the service cannot answer (down, timeout, 5xx) -> TransientError: the shared processor retries 3 times, then dead-letters;
* the service refuses our request or returns nonsense -> PermanentError: retrying cannot help, dead-letter at once.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import httpx
from platform_kit import PermanentError, TransientError

from ..domain.worker import PropertyInfo


class HttpPropertyDirectory:
    def __init__(self, base_url: str, *, timeout: float = 3.0, client: httpx.Client | None = None) -> None:
        self._client = client or httpx.Client(base_url=base_url, timeout=timeout)

    def _post(self, path: str, body: dict) -> httpx.Response:
        try:
            response = self._client.post(path, json=body)
        except httpx.TransportError as exc:  # connection refused, DNS, timeouts
            raise TransientError(f"property-service unreachable: {type(exc).__name__}: {exc}") from exc
        if response.status_code >= 500 or response.status_code == 429:
            raise TransientError(f"property-service answered {response.status_code}")
        return response

    def get_property(self, property_id: str) -> PropertyInfo | None:
        response = self._post("/properties/get", {"property_id": property_id})
        if response.status_code == 404:
            return None
        data = self._data(response, "get")
        try:
            return PropertyInfo(
                property_id=data["property_id"],
                host_id=data["host_id"],
                status=data["status"],
                capacity=int(data["capacity"]),
                nightly_price=Decimal(str(data["nightly_price"])),
                cleaning_fee=Decimal(str(data["cleaning_fee"])),
                instant_book=bool(data.get("instant_book", False)),
            )
        except (KeyError, ValueError, ArithmeticError) as exc:
            raise PermanentError(f"property-service returned an unreadable property: {exc!r}") from exc

    def dates_available(self, property_id: str, check_in: date, check_out: date) -> bool:
        response = self._post(
            "/properties/availability",
            {
                "action": "QUERY",
                "property_id": property_id,
                "start_date": check_in.isoformat(),
                "end_date": check_out.isoformat(),
            },
        )
        if response.status_code == 404:  # the listing vanished between the two calls: let the retry find out properly
            raise TransientError("property disappeared while its dates were being checked")
        data = self._data(response, "availability")
        if "is_available" not in data:
            raise PermanentError("property-service answered a QUERY without is_available")
        return bool(data["is_available"])

    @staticmethod
    def _data(response: httpx.Response, what: str) -> dict:
        if response.status_code != 200:
            raise PermanentError(f"property-service refused {what}: {response.status_code} {response.text[:200]}")
        try:
            return response.json()["data"]
        except (ValueError, KeyError, TypeError) as exc:
            raise PermanentError(f"property-service sent a {what} answer without data: {exc!r}") from exc
