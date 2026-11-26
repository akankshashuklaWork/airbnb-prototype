"""The worker's data-access contract (R-3.4): decisions in, ONE transaction out.

`save_outcome` writes the reservation, its history row, the outbox event and the `processed_events` marker together
(ADR-004). If any part fails nothing is saved, so a crash can never leave a reservation without its event, or an event
without its reservation. It returns False when this message was already handled (a duplicate delivery).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol


@dataclass(frozen=True)
class Outcome:
    """What the worker decided about one booking.requested message."""

    reservation_id: str
    property_id: str
    guest_id: str
    host_id: str
    check_in: date
    check_out: date
    guest_count: int
    price_breakdown: dict[str, Any]
    status: str  # PENDING | REJECTED
    reason: str | None  # why it was rejected (reason_code), None for PENDING
    guest_message: str | None
    ai_task_id: str | None
    idempotency_key: str  # the booking.requested envelope's key; UNIQUE on reservations
    trace_id: str
    event_topic: str  # booking.pending | booking.rejected
    event: dict[str, Any]  # the full, already validated envelope


class ReservationRepository(Protocol):
    def save_outcome(self, outcome: Outcome, consumer_group: str) -> bool: ...

    def guest_has_overlapping_reservation(
        self, guest_id: str, property_id: str, check_in: date, check_out: date, idempotency_key: str
    ) -> bool:
        """A PENDING/CONFIRMED reservation by this guest on this property that overlaps, under a DIFFERENT key."""

    def has_ai_approval(self, task_id: str, property_id: str) -> bool: ...

    def ping(self) -> None: ...
