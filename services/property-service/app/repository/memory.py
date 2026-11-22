"""In-memory repository for unit tests. A lock stands in for the MySQL transaction + row lock."""
from __future__ import annotations

import threading

from ..models.property import Property
from .base import OutboxEvent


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

    def ping(self) -> None:
        return None
