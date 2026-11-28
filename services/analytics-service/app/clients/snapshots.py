"""Complete account snapshots through existing APIs, under one three-second deadline."""
from __future__ import annotations

import asyncio
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx

from ..config import Settings

STATUSES = ("PENDING", "CONFIRMED", "DECLINED", "REJECTED", "CANCELLED", "EXPIRED")
PAGE_SIZE = 50


def money(value: Any) -> Decimal:
    if isinstance(value, bool):
        raise ValueError("Invalid money")
    try:
        amount = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValueError("Invalid money") from exc
    if not amount.is_finite() or amount < 0:
        raise ValueError("Invalid money")
    return amount


def _booking(row: dict, owner: str, role: str, property_id: str | None = None) -> None:
    for key in ("reservation_id", "property_id", "guest_id", "host_id"):
        if not isinstance(row.get(key), str) or not row[key]:
            raise ValueError("Incomplete reservation")
    if row[f"{role}_id"] != owner or (property_id is not None and row["property_id"] != property_id):
        raise ValueError("Reservation outside caller scope")
    if row.get("status") not in STATUSES:
        raise ValueError("Unknown reservation status")
    created = datetime.fromisoformat(row["booking_datetime"].replace("Z", "+00:00"))
    if created.tzinfo is None or date.fromisoformat(row["check_out"]) <= date.fromisoformat(row["check_in"]):
        raise ValueError("Invalid reservation dates")
    price = row.get("price_breakdown")
    if not isinstance(price, dict):
        raise ValueError("Missing reservation price")
    if row["status"] != "REJECTED":
        money(price.get("nightly_price"))


class SnapshotClient:
    def __init__(self, settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None):
        self.settings, self.transport = settings, transport

    async def guest(self, owner: str, token: str, trace_id: str) -> list[dict]:
        async with asyncio.timeout(3), self._client(token, trace_id) as client:
            rows = await self._pages(client, self.settings.booking_base_url, "/bookings/byGuest",
                                     {"guest_id": owner}, "reservation_id", 10_000)
            for row in rows:
                _booking(row, owner, "guest")
            return rows

    async def host(self, owner: str, token: str, trace_id: str) -> tuple[list[dict], list[dict]]:
        async with asyncio.timeout(3), self._client(token, trace_id) as client:
            properties = await self._pages(client, self.settings.property_base_url, "/properties/search",
                                           {"host_id": owner}, "property_id", 1000)
            bookings = []
            for prop in properties:
                if prop.get("host_id", owner) != owner:
                    raise ValueError("Property outside caller scope")
                money(prop["nightly_price"])
                rows = await self._pages(client, self.settings.booking_base_url, "/bookings/byProperty",
                                         {"property_id": prop["property_id"]}, "reservation_id", 10_000)
                for row in rows:
                    _booking(row, owner, "host", prop["property_id"])
                bookings.extend(rows)
            return properties, bookings

    def _client(self, token: str, trace_id: str) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=self.transport, timeout=3, headers={
            "Authorization": f"Bearer {token}", "X-Trace-Id": trace_id,
        })

    @staticmethod
    async def _pages(client, base_url, path, filters, identity, max_pages):
        rows, seen, total = [], set(), None
        for number in range(1, max_pages + 1):
            response = await client.post(base_url.rstrip("/") + path,
                                         json={**filters, "page": number, "page_size": PAGE_SIZE})
            response.raise_for_status()
            document = response.json()
            page, batch = document.get("page"), document.get("data")
            if not isinstance(page, dict) or not isinstance(batch, list):
                raise ValueError("Snapshot missing pagination")
            count = page.get("total")
            if (type(count) is not int or count < 0 or page.get("page") != number
                    or page.get("page_size") != PAGE_SIZE or (total is not None and total != count)):
                raise ValueError("Snapshot pagination changed")
            total = count
            if len(batch) != min(PAGE_SIZE, total - len(rows)):
                raise ValueError("Incomplete snapshot page")
            for row in batch:
                key = row.get(identity) if isinstance(row, dict) else None
                if not isinstance(key, str) or not key or key in seen:
                    raise ValueError("Repeated or invalid snapshot identity")
                seen.add(key)
            rows.extend(batch)
            if len(rows) == total:
                return rows
        raise ValueError("Snapshot exceeds upstream pagination limit")
