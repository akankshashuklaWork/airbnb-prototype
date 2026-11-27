"""In-memory repository for unit tests. A lock stands in for the MySQL transaction + row lock."""
from __future__ import annotations

import threading
import uuid
from collections import Counter
from datetime import date, timedelta
from typing import Any

from ..models.property import Property
from ..models.search import SearchCriteria
from .base import (
    MAX_CITIES,
    AvailabilityEventBuilder,
    AvailabilityView,
    BlockNotFound,
    DatesUnavailable,
    EventBuilder,
    Facets,
    NotAHostBlock,
    OutboxEvent,
    ReservationMismatch,
    SavedEventBuilder,
    StaleAvailability,
    StaleVersion,
)


class InMemoryPropertyRepository:
    def __init__(self) -> None:
        self.properties: dict[str, Property] = {}
        self.outbox: list[OutboxEvent] = []
        self.booked_nights: dict[str, set[date]] = {}  # calendar_nights: property_id -> held nights
        self.blocks: dict[str, dict] = {}  # availability_blocks by availability_id
        self.saved: dict[str, dict[str, int]] = {}  # guest_id -> {property_id: save order}
        self._saved_seq = 0
        self._saved_changes: dict[tuple[str, str], int] = {}  # (guest, property) -> changes so far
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

    # --- availability (same rules as the MySQL repository; the lock stands in for SELECT ... FOR UPDATE) ----------

    def query_availability(self, property_id: str, start: date, end: date) -> AvailabilityView | None:
        prop = self.get_property(property_id)
        if prop is None:
            return None
        blocks = sorted((b for b in self.blocks.values() if b["property_id"] == property_id and b["status"] == "ACTIVE"
                         and b["start_date"] < end and b["end_date"] > start), key=lambda b: (b["start_date"], b["id"]))
        out = [{"availability_id": b["id"], "start_date": b["start_date"].isoformat(),
                "end_date": b["end_date"].isoformat(), "source": b["source"]} for b in blocks]
        return AvailabilityView(prop.availability_version, out, self._taken(property_id, start, end))

    def add_block(self, property_id: str, start: date, end: date, *, source: str, reservation_id: str | None,
                  expected_version: int | None, make_event: AvailabilityEventBuilder) -> tuple[str, int, bool] | None:
        with self._lock:
            prop = self._calendar(property_id, expected_version)
            if prop is None:
                return None
            held = next((b for b in self.blocks.values() if reservation_id and b["reservation_id"] == reservation_id), None)
            if held is not None:
                if (held["property_id"], held["start_date"], held["end_date"], held["status"]) != (
                        property_id, start, end, "ACTIVE"):
                    raise ReservationMismatch(reservation_id)
                return held["id"], prop.availability_version, True
            taken = self._taken(property_id, start, end)
            if taken:
                raise DatesUnavailable(taken)
            block_id = f"avail-{uuid.uuid4()}"
            version = prop.availability_version + 1
            event = make_event(version, start, end, reservation_id, source)
            self.blocks[block_id] = {"id": block_id, "property_id": property_id, "start_date": start, "end_date": end,
                                     "status": "ACTIVE", "source": source, "reservation_id": reservation_id}
            self.booked_nights.setdefault(property_id, set()).update(_nights(start, end))
            self.properties[property_id] = prop.model_copy(update={"availability_version": version})
            self.outbox.append(event)
            return block_id, version, False

    def remove_block(self, property_id: str, *, availability_id: str | None, reservation_id: str | None,
                     make_event: AvailabilityEventBuilder) -> int | None:
        with self._lock:
            prop = self._calendar(property_id, None)
            if prop is None:
                return None
            block = next((b for b in self.blocks.values() if b["property_id"] == property_id and (
                b["id"] == availability_id if availability_id else b["reservation_id"] == reservation_id)), None)
            if block is None:
                raise BlockNotFound(availability_id or reservation_id)
            if availability_id and block["source"] != "HOST":
                raise NotAHostBlock(availability_id)
            if block["status"] == "RELEASED":
                return prop.availability_version
            version = prop.availability_version + 1
            event = make_event(version, block["start_date"], block["end_date"], block["reservation_id"], block["source"])
            block["status"] = "RELEASED"
            self.booked_nights[property_id] -= set(_nights(block["start_date"], block["end_date"]))
            self.properties[property_id] = prop.model_copy(update={"availability_version": version})
            self.outbox.append(event)
            return version

    def _calendar(self, property_id: str, expected_version: int | None) -> Property | None:
        prop = self.get_property(property_id)
        if prop is not None and expected_version is not None and expected_version != prop.availability_version:
            raise StaleAvailability(prop.availability_version)
        return prop

    def _taken(self, property_id: str, start: date, end: date) -> list[date]:
        return sorted(n for n in self.booked_nights.get(property_id, set()) if start <= n < end)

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

    def facets(self, city_prefix: str | None) -> Facets:
        live = [p for p in self.properties.values() if p.status == "ACTIVE"
                and (city_prefix is None or p.city.casefold().startswith(city_prefix.casefold()))]
        cities = Counter((p.city, p.state) for p in live)
        types = Counter(p.property_type for p in live)
        return Facets(
            cities=sorted(((c, st, n) for (c, st), n in cities.items()), key=lambda r: (-r[2], r[0], r[1]))[:MAX_CITIES],
            types=sorted(types.items(), key=lambda r: (-r[1], r[0])),
            price=(min(p.nightly_price for p in live), max(p.nightly_price for p in live)) if live else None,
            capacity_max=max((p.capacity for p in live), default=None),
        )

    def set_saved(self, guest_id: str, property_id: str, save: bool, make_event: SavedEventBuilder) -> bool | None:
        with self._lock:
            if self.get_property(property_id) is None:
                return None
            mine = self.saved.setdefault(guest_id, {})
            if save == (property_id in mine):
                return save  # nothing changed: no event
            pair = (guest_id, property_id)
            event = make_event(self._saved_changes.get(pair, 0) + 1)
            if save:
                self._saved_seq += 1
                mine[property_id] = self._saved_seq
            else:
                del mine[property_id]
            self._saved_changes[pair] = self._saved_changes.get(pair, 0) + 1
            self.outbox.append(event)
            return save

    def list_saved(self, guest_id: str, offset: int, limit: int) -> tuple[list[Property], int]:
        mine = self.saved.get(guest_id, {})
        live = sorted((pid for pid in mine if self.get_property(pid) is not None), key=lambda pid: (-mine[pid], pid))
        return [self.properties[pid] for pid in live[offset:offset + limit]], len(live)

    def saved_among(self, guest_id: str, property_ids: list[str]) -> set[str]:
        return set(property_ids) & set(self.saved.get(guest_id, {}))

    def ping(self) -> None:
        return None


_SORT_KEYS = {  # property_id last, so equal rows always come back in the same order (stable paging)
    "rating_desc": lambda p: (-p.rating, p.nightly_price, p.property_id),
    "price_asc": lambda p: (p.nightly_price, -p.rating, p.property_id),
    "price_desc": lambda p: (-p.nightly_price, -p.rating, p.property_id),
}


def _nights(start: date, end: date) -> list[date]:
    return [start + timedelta(days=i) for i in range((end - start).days)]
