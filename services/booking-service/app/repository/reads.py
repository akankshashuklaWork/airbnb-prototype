"""The read side of the reservation data-access layer (R-3.4), and the one place that turns a row into JSON.

Both repositories (MySQL and in-memory) return rows with Python types (dates, datetimes, a price dict or JSON text);
`format_reservation` / `format_history` make them JSON-ready, so the API answers identically whichever one is behind it.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any, Protocol


class ReservationReader(Protocol):
    def get_reservation(self, reservation_id: str) -> dict[str, Any] | None: ...

    def get_history(self, reservation_id: str) -> list[dict[str, Any]]: ...

    def list_by_guest(
        self, guest_id: str, statuses: list[str] | None, upcoming: bool | None, today: date, limit: int, offset: int
    ) -> tuple[list[dict[str, Any]], int]: ...

    def list_by_host(
        self, host_id: str, statuses: list[str] | None, limit: int, offset: int
    ) -> tuple[list[dict[str, Any]], int]: ...

    def list_by_property(
        self,
        property_id: str,
        statuses: list[str] | None,
        date_from: date | None,
        date_to: date | None,
        limit: int,
        offset: int,
    ) -> tuple[list[dict[str, Any]], int]: ...


def _utc(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"  # the database stores UTC


def format_reservation(row: dict[str, Any]) -> dict[str, Any]:
    price = row["price_breakdown"]
    return {
        "reservation_id": row["reservation_id"],
        "property_id": row["property_id"],
        "guest_id": row["guest_id"],
        "host_id": row["host_id"],
        "check_in": row["check_in"].isoformat(),
        "check_out": row["check_out"].isoformat(),
        "guest_count": int(row["guest_count"]),
        "price_breakdown": json.loads(price) if isinstance(price, str) else price,
        "booking_datetime": _utc(row["booking_datetime"]),
        "status": row["status"],
        "cancelled_by": row.get("cancelled_by"),
        "cancellation_reason": row.get("cancellation_reason"),
        "guest_message": row.get("guest_message"),
        "ai_task_id": row.get("ai_task_id"),
        "row_version": int(row["row_version"]),
        "trace_id": row["trace_id"],
    }


def format_history(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "from_status": row["from_status"],
        "to_status": row["to_status"],
        "changed_by": row["changed_by"],
        "reason": row["reason"],
        "changed_at": _utc(row["changed_at"]),
    }
