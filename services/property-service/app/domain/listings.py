"""Business rules for listings (US-11). No HTTP and no SQL here: easy to unit-test (R-3.4)."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from api_contract import ApiError, ErrorCode
from event_contracts import make_envelope, message_key, validate_envelope

from ..models.property import Property, PropertyCreate, PropertyUpdate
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
    def __init__(self, repo: PropertyRepository) -> None:
        self.repo = repo

    def create(self, actor: Claims, data: PropertyCreate, trace_id: str) -> dict[str, Any]:
        self._require_host(actor)
        fields = data.model_dump()
        prop = Property(property_id=f"property-{uuid.uuid4()}", host_id=actor.sub,
                        created_datetime=datetime.now(UTC), **fields)
        # A create also emits property.updated (row_version 1) so search caches and dashboards learn about new listings.
        event = property_updated_event(None, prop, sorted(fields), actor, trace_id)
        self.repo.create_property(prop, event)
        return prop.to_response()

    def get(self, property_id: str) -> dict[str, Any]:
        return self._load(property_id).to_response()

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
        def make_event(before: Property, after: Property) -> OutboxEvent:
            return property_updated_event(before, after, sorted(changes), actor, trace_id)

        try:
            updated = self.repo.update_property(property_id, changes, expected, make_event)
        except StaleVersion as exc:
            raise ApiError.conflict(ErrorCode.STALE_VERSION, "The listing was changed by someone else; reload and retry",
                                    {"current_version": exc.current_version}) from exc
        if updated is None:  # deleted between the ownership check and the write
            raise self._not_found(property_id)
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
