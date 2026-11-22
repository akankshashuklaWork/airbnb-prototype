"""In-memory repository for unit tests. A lock stands in for the MySQL transaction + row lock."""
from __future__ import annotations

import threading
from datetime import date, timedelta
from typing import Any

from ..models.property import Property
from ..models.search import SearchCriteria
from .base import EventBuilder, OutboxEvent, StaleVersion


class InMemoryPropertyRepository:
    def __init__(self) -> None:
        self.properties: dict[str, Property] = {}
        self.outbox: list[OutboxEvent] = []
        self.booked_nights: dict[str, set[date]] = {}  # stands in for calendar_nights until US-13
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

    def search(self, criteria: SearchCriteria) -> tuple[list[Property], int]:
        hits = [p for p in self.properties.values() if self._matches(p, criteria)]
        hits.sort(key=_SORT_KEYS[criteria.sort])
        return hits[criteria.offset:criteria.offset + criteria.limit], len(hits)

    def _matches(self, p: Property, c: SearchCriteria) -> bool:
        if p.status not in c.statuses:
            return False
        if c.check_in and c.check_out:
            nights = {c.check_in + timedelta(days=i) for i in range((c.check_out - c.check_in).days)}
            if nights & self.booked_nights.get(p.property_id, set()):
                return False
        return all((
            c.city is None or p.city.casefold() == c.city.casefold(),
            c.min_price is None or p.nightly_price >= c.min_price,
            c.max_price is None or p.nightly_price <= c.max_price,
            c.property_type is None or p.property_type == c.property_type,
            c.guests is None or p.capacity >= c.guests,
            set(c.amenities) <= set(p.amenities),
            c.min_rating is None or p.rating >= c.min_rating,
            c.host_id is None or p.host_id == c.host_id,
        ))

    def ping(self) -> None:
        return None


_SORT_KEYS = {  # property_id last, so equal rows always come back in the same order (stable paging)
    "rating_desc": lambda p: (-p.rating, p.nightly_price, p.property_id),
    "price_asc": lambda p: (p.nightly_price, -p.rating, p.property_id),
    "price_desc": lambda p: (-p.nightly_price, -p.rating, p.property_id),
}
