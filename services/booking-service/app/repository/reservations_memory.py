"""In-memory ReservationRepository for the worker's unit tests (no database). Same behaviour as the MySQL one."""

from __future__ import annotations

import threading
from datetime import UTC, date, datetime
from typing import Any

from .reservations import Outcome


class InMemoryReservationRepository:
    def __init__(self) -> None:
        self.reservations: dict[str, Outcome] = {}
        self.history: list[tuple[str, str | None, str, str | None]] = []  # reservation_id, from, to, reason
        self.outbox: list[tuple[str, str, dict]] = []  # topic, key, envelope
        self.processed: set[tuple[str, str]] = set()
        self.approvals: set[tuple[str, str]] = set()  # (task_id, property_id) with an approved decision
        self.rows: dict[str, dict[str, Any]] = {}  # what the read endpoints see, in the same shape as the MySQL rows
        self.history_rows: dict[str, list[dict[str, Any]]] = {}
        self._lock = threading.Lock()

    def save_outcome(self, outcome: Outcome, consumer_group: str) -> bool:
        with self._lock:
            marker = (consumer_group, outcome.idempotency_key)
            if marker in self.processed or any(
                o.idempotency_key == outcome.idempotency_key for o in self.reservations.values()
            ):
                return False
            self.processed.add(marker)
            self.reservations[outcome.reservation_id] = outcome
            self.history.append((outcome.reservation_id, None, outcome.status, outcome.reason))
            self.outbox.append((outcome.event_topic, outcome.property_id, outcome.event))
            now = datetime.now(UTC).replace(tzinfo=None)
            self.rows[outcome.reservation_id] = {
                "reservation_id": outcome.reservation_id,
                "property_id": outcome.property_id,
                "guest_id": outcome.guest_id,
                "host_id": outcome.host_id,
                "check_in": outcome.check_in,
                "check_out": outcome.check_out,
                "guest_count": outcome.guest_count,
                "price_breakdown": outcome.price_breakdown,
                "booking_datetime": now,
                "status": outcome.status,
                "cancelled_by": None,
                "cancellation_reason": None,
                "guest_message": outcome.guest_message,
                "ai_task_id": outcome.ai_task_id,
                "row_version": 1,
                "trace_id": outcome.trace_id,
            }
            self.history_rows[outcome.reservation_id] = [
                {
                    "from_status": None,
                    "to_status": outcome.status,
                    "changed_by": "system-booking-worker",
                    "reason": outcome.reason,
                    "changed_at": now,
                }
            ]
            return True

    def guest_has_overlapping_reservation(
        self, guest_id: str, property_id: str, check_in: date, check_out: date, idempotency_key: str
    ) -> bool:
        return any(
            o.guest_id == guest_id
            and o.property_id == property_id
            and o.status in ("PENDING", "CONFIRMED")
            and o.check_in < check_out
            and o.check_out > check_in
            and o.idempotency_key != idempotency_key
            for o in self.reservations.values()
        )

    def has_ai_approval(self, task_id: str, property_id: str) -> bool:
        return (task_id, property_id) in self.approvals

    def ping(self) -> None:
        return None

    # --- reads (US-20 part A) ----------------------------------------------------------------------------------
    def get_reservation(self, reservation_id: str) -> dict[str, Any] | None:
        return self.rows.get(reservation_id)

    def get_history(self, reservation_id: str) -> list[dict[str, Any]]:
        return list(self.history_rows.get(reservation_id, []))

    def list_by_guest(
        self, guest_id: str, statuses: list[str] | None, upcoming: bool | None, today: date, limit: int, offset: int
    ) -> tuple[list[dict[str, Any]], int]:
        rows = [
            r
            for r in self.rows.values()
            if r["guest_id"] == guest_id
            and (not statuses or r["status"] in statuses)
            and (upcoming is None or (r["check_out"] > today) == upcoming)
        ]
        rows.sort(key=lambda r: (r["booking_datetime"], r["reservation_id"]), reverse=True)
        return rows[offset : offset + limit], len(rows)

    def list_by_property(
        self,
        property_id: str,
        statuses: list[str] | None,
        date_from: date | None,
        date_to: date | None,
        limit: int,
        offset: int,
    ) -> tuple[list[dict[str, Any]], int]:
        rows = [
            r
            for r in self.rows.values()
            if r["property_id"] == property_id
            and (not statuses or r["status"] in statuses)
            and (date_from is None or r["check_out"] > date_from)
            and (date_to is None or r["check_in"] < date_to)
        ]
        rows.sort(key=lambda r: (r["check_in"], r["reservation_id"]))
        return rows[offset : offset + limit], len(rows)
