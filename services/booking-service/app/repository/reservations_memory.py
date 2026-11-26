"""In-memory ReservationRepository for the worker's unit tests (no database). Same behaviour as the MySQL one."""

from __future__ import annotations

import threading
from datetime import date

from .reservations import Outcome


class InMemoryReservationRepository:
    def __init__(self) -> None:
        self.reservations: dict[str, Outcome] = {}
        self.history: list[tuple[str, str | None, str, str | None]] = []  # reservation_id, from, to, reason
        self.outbox: list[tuple[str, str, dict]] = []  # topic, key, envelope
        self.processed: set[tuple[str, str]] = set()
        self.approvals: set[tuple[str, str]] = set()  # (task_id, property_id) with an approved decision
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
