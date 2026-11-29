"""Business rules for listings (US-11). No HTTP and no SQL here: easy to unit-test (R-3.4)."""
from __future__ import annotations

import time
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, get_args

from api_contract import ApiError, ErrorCode
from event_contracts import make_envelope, message_key, validate_envelope

from ..cache import SearchCache
from ..models.property import Amenity, Property, PropertyCreate, PropertyUpdate
from ..models.search import FacetsRequest, SearchCriteria, SearchRequest
from ..repository.base import OutboxEvent, PropertyRepository, StaleVersion
from .security import Claims

TOPIC = "property.updated"
_LIST_FIELDS = {"amenities", "images"}  # changed_fields lists them; old/new carry only scalar values (contract 3.2)


def _plain(value: Any) -> Any:
    return float(value) if isinstance(value, Decimal) else value


def property_updated_event(before: Property | None, after: Property, changed: list[str], actor: Claims,
                           trace_id: str) -> OutboxEvent:
    scalars = [f for f in changed if f not in _LIST_FIELDS]
    payload: dict[str, Any] = {
        "property_id": after.property_id, "host_id": after.host_id, "city": after.city,
        "changed_fields": changed, "row_version": after.row_version,
        "new": {f: _plain(getattr(after, f)) for f in scalars},
    }
    if before is not None:
        payload["old"] = {f: _plain(getattr(before, f)) for f in scalars}
    envelope = make_envelope(
        TOPIC, "property", after.property_id, payload, actor_id=actor.sub, trace_id=trace_id,
        idempotency_key=f"{TOPIC}-{after.property_id}-v{after.row_version}",  # contract 3.2
    )
    validate_envelope(envelope, TOPIC)  # never store an event the consumers would reject
    return OutboxEvent(TOPIC, message_key(TOPIC, envelope), envelope)


class ListingService:
    def __init__(self, repo: PropertyRepository, cache: SearchCache | None = None) -> None:
        self.repo = repo
        self.cache = cache or SearchCache(None)  # no Redis configured: every search is BYPASS

    def create(self, actor: Claims, data: PropertyCreate, trace_id: str) -> dict[str, Any]:
        self._require_host(actor)
        fields = data.model_dump()
        prop = Property(property_id=f"property-{uuid.uuid4()}", host_id=actor.sub,
                        created_datetime=datetime.now(UTC), **fields)
        # A create also emits property.updated (row_version 1) so search caches and dashboards learn about new listings.
        event = property_updated_event(None, prop, sorted(fields), actor, trace_id)
        self.repo.create_property(prop, event)
        self.cache.invalidate(prop.city)  # after the commit (ADR-006)
        return prop.to_response()

    def get(self, property_id: str) -> dict[str, Any]:
        return self._load(property_id).to_response()

    def search(self, actor: Claims | None, req: SearchRequest) -> tuple[list[dict[str, Any]], int, dict[str, Any]]:
        """US-12. Guests see ACTIVE listings only; a host filtering on their own host_id also sees DRAFT/INACTIVE."""
        statuses: tuple[str, ...] = ("ACTIVE",)
        if req.host_id is not None:
            if actor is None:
                raise ApiError.unauthenticated("host_id filter needs the host's token")
            if actor.role != "host" or actor.sub != req.host_id:
                raise ApiError.forbidden("You can only filter on your own host_id", ErrorCode.NOT_OWNER)
            statuses = ("DRAFT", "ACTIVE", "INACTIVE")
        criteria = SearchCriteria(
            city=req.city, check_in=req.check_in, check_out=req.check_out, min_price=req.min_price,
            max_price=req.max_price, property_type=req.property_type, guests=req.guests,
            amenities=tuple(sorted(set(req.amenities))), min_rating=req.min_rating, host_id=req.host_id,
            statuses=statuses, sort=req.sort, limit=req.page_size, offset=(req.page - 1) * req.page_size,
        )
        started = time.perf_counter()
        # A host's own-listings view (host_id) shows drafts and must be exact: it never uses the cache.
        key = self.cache.key_for(req.city, asdict(criteria)) if req.host_id is None else None  # namespace BEFORE MySQL
        if key is not None and (hit := self.cache.get(key)) is not None:
            return self._mark_saved(actor, hit["rows"]), hit["total"], self._meta("HIT", started)
        props, total = self.repo.search(criteria)
        rows = [self._search_row(p, req) for p in props]
        if key is None:
            return self._mark_saved(actor, rows), total, self._meta("BYPASS", started)
        self.cache.put(key, {"rows": rows, "total": total})  # stored WITHOUT the per-guest saved flag
        return self._mark_saved(actor, rows), total, self._meta("MISS", started)

    def _mark_saved(self, actor: Claims | None, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Spec: a `saved` flag when a guest token is sent. Added after the cache, so one guest's flags never leak."""
        if actor is None or actor.role != "guest" or not rows:
            return rows
        mine = self.repo.saved_among(actor.sub, [r["property_id"] for r in rows])
        return [{**r, "saved": r["property_id"] in mine} for r in rows]

    def _meta(self, cache: str, started: float) -> dict[str, Any]:
        mysql = getattr(self.repo, "search_strategy", "mysql_indexed")  # mysql_no_index only in the US-16 benchmark mode
        return {"cache": cache, "took_ms": round((time.perf_counter() - started) * 1000, 1),
                "strategy": mysql if cache == "BYPASS" else "cached"}

    def facets(self, req: FacetsRequest) -> dict[str, Any]:
        """Public. The guest's typed text narrows the lists; the amenity vocabulary is always the whole one."""
        f = self.repo.facets(req.city)
        return {
            "cities": [{"city": c, "state": st, "count": n} for c, st, n in f.cities],
            "property_types": [{"type": t, "count": n} for t, n in f.types],
            "amenities": list(get_args(Amenity)),
            "price": {"min": float(f.price[0]), "max": float(f.price[1])} if f.price else None,
            "capacity": {"max": f.capacity_max},
        }

    @staticmethod
    def _search_row(p: Property, req: SearchRequest) -> dict[str, Any]:
        full = p.to_response()
        row = {k: full[k] for k in ("property_id", "title", "property_type", "city", "state", "nightly_price",
                                    "cleaning_fee", "capacity", "bedrooms", "bathrooms", "rating", "review_count",
                                    "amenities")}
        row["images"] = full["images"][:5]  # spec: up to 5, for the card carousel
        if req.check_in is not None:
            row["available_for_dates"] = {"check_in": req.check_in.isoformat(), "check_out": req.check_out.isoformat()}
        return row

    def update(self, actor: Claims, data: PropertyUpdate, trace_id: str) -> dict[str, Any]:
        self._require_owner(actor, data.property_id)
        changes = data.changes()
        return self._write(actor, data.property_id, changes, data.expected_row_version, trace_id).to_response()

    def delete(self, actor: Claims, property_id: str, trace_id: str) -> dict[str, Any]:
        """Soft delete: the row stays (old reservations and reviews still point at it) but it is gone from get/search."""
        self._require_owner(actor, property_id)
        self._write(actor, property_id, {"status": "DELETED"}, None, trace_id)
        return {"property_id": property_id, "status": "DELETED"}

    # --- helpers ---------------------------------------------------------------------------------------------------

    def _write(self, actor: Claims, property_id: str, changes: dict[str, Any], expected: int | None,
               trace_id: str) -> Property:
        cities: set[str] = set()

        def make_event(before: Property, after: Property) -> OutboxEvent:
            cities.update((before.city, after.city))  # a listing moved to another city leaves both caches
            return property_updated_event(before, after, sorted(changes), actor, trace_id)

        try:
            updated = self.repo.update_property(property_id, changes, expected, make_event)
        except StaleVersion as exc:
            raise ApiError.conflict(ErrorCode.STALE_VERSION, "The listing was changed by someone else; reload and retry",
                                    {"current_version": exc.current_version}) from exc
        if updated is None:  # deleted between the ownership check and the write
            raise self._not_found(property_id)
        self.cache.invalidate(*cities)  # after the commit (ADR-006)
        return updated

    def _load(self, property_id: str) -> Property:
        prop = self.repo.get_property(property_id)
        if prop is None:
            raise self._not_found(property_id)
        return prop

    @staticmethod
    def _not_found(property_id: str) -> ApiError:
        return ApiError.not_found(ErrorCode.PROPERTY_NOT_FOUND, "No such property", {"property_id": property_id})

    @staticmethod
    def _require_host(actor: Claims) -> None:
        if actor.role != "host":
            raise ApiError.forbidden("Only hosts can manage listings")

    def _require_owner(self, actor: Claims, property_id: str) -> None:
        self._require_host(actor)
        if self._load(property_id).host_id != actor.sub:
            raise ApiError.forbidden("You do not own this listing", ErrorCode.NOT_OWNER)
