"""The data-access contract. The domain talks to this protocol; MySQL and in-memory implementations satisfy it (R-3.4).

Every write that must produce a Kafka event takes an `OutboxEvent` (or a function that builds one from the stored row)
and must save the row change and the outbox row in ONE transaction (transactional outbox, ADR-004). The relay that
publishes outbox rows to Kafka is US-14.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Protocol

from ..models.property import Property
from ..models.search import SearchCriteria


class RepositoryUnavailable(Exception):
    """The database cannot be reached. No state changed; the caller may retry."""


class StaleVersion(Exception):
    """`expected_row_version` did not match the stored row_version."""

    def __init__(self, current_version: int) -> None:
        super().__init__(f"current row_version is {current_version}")
        self.current_version = current_version


class DatesUnavailable(Exception):
    """At least one requested night is already held by another block or reservation."""

    def __init__(self, nights: list[date]) -> None:
        super().__init__(f"{len(nights)} night(s) taken")
        self.nights = nights


class StaleAvailability(Exception):
    """`expected_version` did not match properties.availability_version."""

    def __init__(self, current_version: int) -> None:
        super().__init__(f"current availability_version is {current_version}")
        self.current_version = current_version


class BlockNotFound(Exception):
    """No availability block with that availability_id / reservation_id on this property."""


class NotAHostBlock(Exception):
    """UNBLOCK was asked for a reservation's nights; those are freed only by cancelling the reservation (RELEASE)."""


class ReservationMismatch(Exception):
    """The reservation_id already holds different nights, or was released: a retry must repeat the same request."""


MAX_CITIES = 20  # suggestions, not a directory


@dataclass(frozen=True)
class Facets:
    """What exists among the ACTIVE listings, for search suggestions and filter bounds (docs/api-specification.md 3)."""

    cities: list[tuple[str, str, int]]  # city, state, how many listings; most listings first
    types: list[tuple[str, int]]
    price: tuple[Decimal, Decimal] | None  # lowest and highest nightly price, None when nothing matches
    capacity_max: int | None


@dataclass(frozen=True)
class AvailabilityView:
    version: int
    blocks: list[dict[str, Any]]  # ACTIVE blocks overlapping the range: availability_id, start_date, end_date, source
    taken_nights: list[date]  # nights inside the range that are held


@dataclass(frozen=True)
class OutboxEvent:
    topic: str
    msg_key: str
    envelope: dict[str, Any]


# Builds property.saved inside the write transaction from n = this guest's change count on this listing (1, 2, ...).
SavedEventBuilder = Callable[[int], OutboxEvent]

# Builds availability.updated inside the write transaction: (new availability_version, start, end, reservation_id, source).
AvailabilityEventBuilder = Callable[[int, date, date, str | None, str], OutboxEvent]

# Builds the event from (row before, row after) inside the write transaction, so it sees the real new row_version.
EventBuilder = Callable[[Property, Property], OutboxEvent]


class PropertyRepository(Protocol):
    def create_property(self, prop: Property, event: OutboxEvent) -> None:
        """Insert the listing, its amenities and images, and the outbox row together."""

    def get_property(self, property_id: str) -> Property | None:
        """The listing, or None if unknown or DELETED."""

    def update_property(
        self, property_id: str, changes: dict[str, Any], expected_row_version: int | None, make_event: EventBuilder,
    ) -> Property | None:
        """Lock the row, check the version, apply the changes, bump row_version, write the outbox row; commit.

        Returns the updated listing, None if unknown or DELETED. Raises StaleVersion on a version mismatch.
        """

    # --- availability ledger (US-13). Every write: lock the property row, check, change, bump availability_version,
    # --- write the outbox row, commit. calendar_nights' PRIMARY KEY (property_id, night) is the final guarantee.

    def query_availability(self, property_id: str, start: date, end: date) -> AvailabilityView | None:
        """None if the property is unknown or DELETED."""

    def add_block(self, property_id: str, start: date, end: date, *, source: str, reservation_id: str | None,
                  expected_version: int | None, make_event: AvailabilityEventBuilder) -> tuple[str, int, bool] | None:
        """Hold the nights. Returns (availability_id, availability_version, already_held), None if no such property.

        A RESERVATION block is idempotent per reservation_id: the same request again returns already_held=True and
        writes nothing. Raises DatesUnavailable, StaleAvailability, ReservationMismatch.
        """

    def remove_block(self, property_id: str, *, availability_id: str | None, reservation_id: str | None,
                     make_event: AvailabilityEventBuilder) -> int | None:
        """Free a block's nights (idempotent). Returns availability_version, None if no such property.

        Raises BlockNotFound; NotAHostBlock when availability_id points at a reservation's block.
        """

    def search(self, criteria: SearchCriteria) -> tuple[list[Property], int]:
        """One page of matching listings in the requested order, plus the total number of matches."""

    def facets(self, city_prefix: str | None) -> Facets: ...

    # --- saved properties (US-06) --------------------------------------------------------------------------------

    def set_saved(self, guest_id: str, property_id: str, save: bool, make_event: SavedEventBuilder) -> bool | None:
        """Save or unsave; write the outbox event ONLY if the state really changed, in the same transaction.

        Returns the saved state afterwards, or None if the property is unknown or DELETED.
        """

    def list_saved(self, guest_id: str, offset: int, limit: int) -> tuple[list[Property], int]:
        """The guest's saved, non-deleted listings, most recently saved first, plus the total."""

    def saved_among(self, guest_id: str, property_ids: list[str]) -> set[str]:
        """Which of these listings the guest has saved (for the `saved` flag on search rows)."""

    def ping(self) -> None:
        """Raises if the database is unreachable (used by /ready)."""
