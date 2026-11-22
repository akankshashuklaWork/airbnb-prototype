"""The data-access contract. The domain talks to this protocol; MySQL and in-memory implementations satisfy it (R-3.4).

Every write that must produce a Kafka event takes an `OutboxEvent` (or a function that builds one from the stored row)
and must save the row change and the outbox row in ONE transaction (transactional outbox, ADR-004). The relay that
publishes outbox rows to Kafka is US-14.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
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


@dataclass(frozen=True)
class OutboxEvent:
    topic: str
    msg_key: str
    envelope: dict[str, Any]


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

    def search(self, criteria: SearchCriteria) -> tuple[list[Property], int]:
        """One page of matching listings in the requested order, plus the total number of matches."""

    def ping(self) -> None:
        """Raises if the database is unreachable (used by /ready)."""
