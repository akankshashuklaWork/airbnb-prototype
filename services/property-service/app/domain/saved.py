"""Saved properties (US-06, REQ-GW-03, REQ-USR-03). Guests save and unsave; each real change writes ONE
`property.saved` event to the outbox, and the user-counter worker turns those events into guests.saved_properties_count.

Why only on a real change: the counter adds 1 per "saved" and subtracts 1 per "unsaved". Saving something that is
already saved must therefore write nothing, or a double click would count twice.
"""
from __future__ import annotations

from typing import Any

from api_contract import ApiError, ErrorCode
from event_contracts import make_envelope, message_key, validate_envelope

from ..models.saved import SavedListRequest, SaveRequest
from ..repository.base import OutboxEvent, PropertyRepository
from .security import Claims

TOPIC = "property.saved"


class SavedService:
    def __init__(self, repo: PropertyRepository) -> None:
        self.repo = repo

    def save(self, actor: Claims, req: SaveRequest, trace_id: str) -> dict[str, Any]:
        self._require_guest(actor)
        verb = "saved" if req.action == "save" else "unsaved"

        def make_event(n: int) -> OutboxEvent:
            # n counts this guest's changes on this listing, so save -> unsave -> save gets three distinct keys
            envelope = make_envelope(
                TOPIC, "property", req.property_id,
                {"property_id": req.property_id, "guest_id": actor.sub, "action": verb},
                actor_id=actor.sub, trace_id=trace_id,
                idempotency_key=f"{TOPIC}-{actor.sub}-{req.property_id}-{verb}-{n}",  # contract 3.2
            )
            validate_envelope(envelope, TOPIC)
            return OutboxEvent(TOPIC, message_key(TOPIC, envelope), envelope)

        saved = self.repo.set_saved(actor.sub, req.property_id, req.action == "save", make_event)
        if saved is None:
            raise ApiError.not_found(ErrorCode.PROPERTY_NOT_FOUND, "No such property", {"property_id": req.property_id})
        return {"property_id": req.property_id, "saved": saved}

    def list_saved(self, actor: Claims, req: SavedListRequest) -> tuple[list[dict[str, Any]], int]:
        self._require_guest(actor)
        props, total = self.repo.list_saved(actor.sub, (req.page - 1) * req.page_size, req.page_size)
        rows = []
        for p in props:
            full = p.to_response()
            card = {k: full[k] for k in ("property_id", "title", "property_type", "city", "state", "nightly_price",
                                         "rating", "review_count", "status")}
            rows.append(card | {"images": full["images"][:5], "saved": True})
        return rows, total

    @staticmethod
    def _require_guest(actor: Claims) -> None:
        if actor.role != "guest":
            raise ApiError.forbidden("Only guests can save properties")
