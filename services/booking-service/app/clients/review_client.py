"""Compose review status through the frozen public listing route, within one request deadline."""

from time import monotonic
from typing import Protocol

import httpx
from api_contract import ApiError, ErrorCode


class ReviewReader(Protocol):
    def reviewed_reservations(self, properties: set[str], trace_id: str | None = None) -> set[str]: ...


class HttpReviewReader:
    def __init__(self, base_url: str, *, client: httpx.Client | None = None, timeout: float = 3.0):
        self._client = client or httpx.Client(base_url=base_url, timeout=timeout)
        self._timeout = timeout

    def reviewed_reservations(self, properties: set[str], trace_id: str | None = None) -> set[str]:
        reviewed: set[str] = set()
        deadline = monotonic() + self._timeout
        try:
            for property_id in sorted(properties):
                page = 1
                while True:
                    remaining = deadline - monotonic()
                    if remaining <= 0:
                        raise httpx.ReadTimeout("Review lookup deadline exceeded")
                    response = self._client.post(
                        "/reviews/byProperty",
                        json={"property_id": property_id, "page": page, "page_size": 50},
                        headers={"X-Trace-Id": trace_id} if trace_id else {},
                        timeout=remaining,
                    )
                    if response.status_code == 404 and page == 1:
                        break  # deleted property with no persisted reviews
                    response.raise_for_status()
                    payload = response.json()
                    rows, meta = payload["data"], payload["page"]
                    if (not isinstance(rows, list) or meta["page"] != page or meta["page_size"] != 50
                            or type(meta["total"]) is not int or meta["total"] < 0):
                        raise ValueError("Invalid review pagination")
                    if len(rows) != min(50, max(0, meta["total"] - (page - 1) * 50)):
                        raise ValueError("Incomplete review page")
                    for row in rows:
                        if row["property_id"] != property_id or not isinstance(row["reservation_id"], str):
                            raise ValueError("Invalid review identity")
                        reviewed.add(row["reservation_id"])
                    if page * 50 >= meta["total"]:
                        break
                    page += 1
        except (httpx.HTTPError, KeyError, TypeError, ValueError) as exc:
            raise ApiError.unavailable(
                ErrorCode.DEPENDENCY_UNAVAILABLE, "Review status is unavailable; please retry your booking history"
            ) from exc
        return reviewed
