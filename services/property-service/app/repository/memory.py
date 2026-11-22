"""In-memory repository for unit tests. A lock stands in for the MySQL transaction + row lock."""
from __future__ import annotations

import threading
from typing import Any

from ..models.property import Property
from .base import EventBuilder, OutboxEvent, StaleVersion


class InMemoryPropertyRepository:
    def __init__(self) -> None:
        self.properties: dict[str, Property] = {}
        self.outbox: list[OutboxEvent] = []
        self._lock = threading.Lock()

    def create_property(self, prop: Property, event: OutboxEvent) -> None:
        with self._lock:
            self.properties[prop.property_id] = prop
            self.outbox.append(event)

    def get_property(self, property_id: str) -> Property | None:
        prop = self.properties.get(property_id)
        return None if prop is None or prop.status == "DELETED" else prop

    def update_property(
        self, property_id: str, changes: dict[str, Any], expected_row_version: int | None, make_event: EventBuilder,
    ) -> Property | None:
        with self._lock:
            before = self.properties.get(property_id)
            if before is None or before.status == "DELETED":
                return None
            if expected_row_version is not None and expected_row_version != before.row_version:
                raise StaleVersion(before.row_version)
            after = before.model_copy(update={**changes, "row_version": before.row_version + 1})
            event = make_event(before, after)  # built before saving: if it fails, nothing is saved
            self.properties[property_id] = after
            self.outbox.append(event)
            return after

    def ping(self) -> None:
        return None
