"""The availability ledger, as booking-service sees it (property-service owns it: docs/database-design.md 5).

RESERVE holds the nights of one reservation; RELEASE frees them. Both are idempotent per reservation_id, which is what
makes "retry after a crash" safe. The database guarantee (one row per property-night) lives in property-service.
"""

from __future__ import annotations

from datetime import date
from typing import Protocol


class DatesUnavailableError(Exception):
    """RESERVE was refused because another reservation or a host block already holds some of those nights."""

    def __init__(self, conflicting_nights: list[str]) -> None:
        super().__init__(f"nights already taken: {conflicting_nights}")
        self.conflicting_nights = conflicting_nights


class AvailabilityLedger(Protocol):
    """Raise DatesUnavailableError for a refused RESERVE; TransientError when property-service cannot answer."""

    def reserve(self, property_id: str, reservation_id: str, check_in: date, check_out: date) -> None: ...

    def release(self, property_id: str, reservation_id: str) -> None: ...
