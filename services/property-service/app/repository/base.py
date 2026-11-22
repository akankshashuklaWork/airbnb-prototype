"""The data-access contract. The domain talks to this protocol; MySQL and in-memory implementations satisfy it (R-3.4).

Every write that must produce a Kafka event takes an `OutboxEvent` (or a function that builds one from the stored row)
and must save the row change and the outbox row in ONE transaction (transactional outbox, ADR-004). The relay that
publishes outbox rows to Kafka is US-14.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from ..models.property import Property


class RepositoryUnavailable(Exception):
    """The database cannot be reached. No state changed; the caller may retry."""


@dataclass(frozen=True)
class OutboxEvent:
    topic: str
    msg_key: str
    envelope: dict[str, Any]


class PropertyRepository(Protocol):
    def create_property(self, prop: Property, event: OutboxEvent) -> None:
        """Insert the listing, its amenities and images, and the outbox row together."""

    def get_property(self, property_id: str) -> Property | None:
        """The listing, or None if unknown or DELETED."""

    def ping(self) -> None:
        """Raises if the database is unreachable (used by /ready)."""
