"""The worker's data-access contract (R-3.4): decisions in, ONE transaction out.

`save_outcome` writes the reservation, its history row, the outbox event and the `processed_events` marker together
(ADR-004). If any part fails nothing is saved, so a crash can never leave a reservation without its event, or an event
without its reservation. It returns False when this message was already handled (a duplicate delivery).
"""
from __future__ import annotations

from contextlib import AbstractContextManager
from dataclasses import dataclass
from datetime import date, datetime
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
    status: str  # PENDING | CONFIRMED (instant-book) | REJECTED
    reason: str | None  # why it was rejected (reason_code); 'INSTANT_BOOK' for an instant confirmation; None for PENDING
    guest_message: str | None
    ai_task_id: str | None
    idempotency_key: str  # the booking.requested envelope's key; UNIQUE on reservations
    trace_id: str
    event_topic: str  # booking.pending | booking.approved | booking.rejected
    event: dict[str, Any]  # the full, already validated envelope


class ReservationRepository(Protocol):
    def save_outcome(self, outcome: Outcome, consumer_group: str) -> bool: ...

    def guest_has_overlapping_reservation(
        self, guest_id: str, property_id: str, check_in: date, check_out: date, idempotency_key: str
    ) -> bool:
        """A PENDING/CONFIRMED reservation by this guest on this property that overlaps, under a DIFFERENT key."""

    def save_ai_approval(self, task_id: str, approval_id: str, decision: str, property_id: str, decided_by: str,
                         decided_at: datetime) -> None: ...

    def has_ai_approval(self, task_id: str, property_id: str) -> bool: ...

    def ping(self) -> None: ...


class ReservationTx(Protocol):
    """The operations a host action may combine inside ONE transaction (approve = confirm + auto-decline + events).

    Everything between `with repo.transaction() as tx:` and the end of the block commits together or not at all.
    """

    def lock(self, reservation_id: str) -> dict[str, Any] | None:
        """The row, locked until the transaction ends (SELECT ... FOR UPDATE), so two hosts cannot both change it."""

    def lock_overlapping_pending(
        self, property_id: str, check_in: date, check_out: date, exclude_reservation_id: str
    ) -> list[dict[str, Any]]:
        """Other PENDING reservations of the property whose stay overlaps [check_in, check_out), locked."""

    def set_status(
        self,
        reservation_id: str,
        to_status: str,
        *,
        changed_by: str,
        reason: str | None,
        trace_id: str,
        cancelled_by: str | None = None,
        cancellation_reason: str | None = None,
    ) -> int:
        """Change the status, add one history row, bump row_version. Returns the new row_version."""

    def add_event(self, topic: str, key: str, envelope: dict[str, Any]) -> None:
        """Write an outbox row; the relay publishes it after the transaction commits."""


class TransactionalReservations(Protocol):
    def transaction(self) -> AbstractContextManager[ReservationTx]: ...
