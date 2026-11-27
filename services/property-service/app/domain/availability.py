"""Availability ledger rules (US-13, REQ-PROP-03/04, core challenge #1 with booking-service).

Who may do what:  QUERY anyone · BLOCK/UNBLOCK the host who owns the listing · RESERVE/RELEASE booking-service only
(role "service"). The repository holds the nights; this module checks permissions and turns failures into API errors.
"""
from __future__ import annotations

from datetime import date
from typing import Any

from api_contract import ApiError, ErrorCode
from event_contracts import make_envelope, message_key, validate_envelope

from ..cache import SearchCache
from ..models.availability import AvailabilityRequest
from ..models.property import Property
from ..repository.base import (
    BlockNotFound,
    DatesUnavailable,
    NotAHostBlock,
    OutboxEvent,
    PropertyRepository,
    ReservationMismatch,
    StaleAvailability,
)
from .security import Claims

TOPIC = "availability.updated"


class AvailabilityService:
    def __init__(self, repo: PropertyRepository, cache: SearchCache | None = None) -> None:
        self.repo = repo
        self.cache = cache or SearchCache(None)

    def handle(self, actor: Claims | None, req: AvailabilityRequest, trace_id: str) -> tuple[int, dict[str, Any]]:
        """Returns (HTTP status, data)."""
        prop = self._property(req.property_id)
        if req.action == "QUERY":
            return 200, self._query(req)
        result = self._change(actor, prop, req, trace_id)
        self.cache.invalidate(prop.city)  # after the commit: date-filtered searches must see the new calendar
        return result

    def _change(self, actor: Claims | None, prop: Property, req: AvailabilityRequest,
                trace_id: str) -> tuple[int, dict[str, Any]]:
        if actor is None:
            raise ApiError.unauthenticated(f"{req.action} needs a token")
        if req.action in ("BLOCK", "UNBLOCK"):
            if actor.role != "host":
                raise ApiError.forbidden("Only the listing's host can block or unblock dates")
            if actor.sub != prop.host_id:
                raise ApiError.forbidden("You do not own this listing", ErrorCode.NOT_OWNER)
        elif actor.role != "service":
            raise ApiError.forbidden(f"{req.action} is called by booking-service only")

        def make_event(version: int, start: date, end: date, reservation_id: str | None, source: str) -> OutboxEvent:
            payload = {"property_id": prop.property_id, "city": prop.city, "action": req.action,
                       "start_date": start.isoformat(), "end_date": end.isoformat(),
                       "availability_version": version, "source": source}
            if reservation_id:
                payload["reservation_id"] = reservation_id
            envelope = make_envelope(TOPIC, "availability", prop.property_id, payload, actor_id=actor.sub,
                                     trace_id=trace_id,
                                     idempotency_key=f"{TOPIC}-{prop.property_id}-v{version}")  # contract 3.2
            validate_envelope(envelope, TOPIC)
            return OutboxEvent(TOPIC, message_key(TOPIC, envelope), envelope)

        try:
            if req.action in ("BLOCK", "RESERVE"):
                source = "HOST" if req.action == "BLOCK" else "RESERVATION"
                result = self.repo.add_block(
                    req.property_id, req.start_date, req.end_date, source=source, reservation_id=req.reservation_id,
                    expected_version=req.expected_version, make_event=make_event)
                if result is None:
                    raise self._not_found(req.property_id)
                availability_id, version, already = result
                if req.action == "BLOCK":
                    return 201, {"availability_id": availability_id, "availability_version": version}
                return 200, {"reserved": True, "availability_id": availability_id, "already_reserved": already,
                             "availability_version": version}
            version = self.repo.remove_block(req.property_id, availability_id=req.availability_id if
                                             req.action == "UNBLOCK" else None,
                                             reservation_id=req.reservation_id if req.action == "RELEASE" else None,
                                             make_event=make_event)
            if version is None:
                raise self._not_found(req.property_id)
            key = "unblocked" if req.action == "UNBLOCK" else "released"
            return 200, {key: True, "availability_version": version}
        except DatesUnavailable as exc:
            nights = [n.isoformat() for n in exc.nights]
            raise ApiError.conflict(ErrorCode.DATES_UNAVAILABLE, f"{len(nights)} of the requested nights are already taken",
                                    {"conflicting_nights": nights}) from exc
        except StaleAvailability as exc:
            raise ApiError.conflict(ErrorCode.STALE_AVAILABILITY, "The calendar changed since you read it; reload and retry",
                                    {"current_version": exc.current_version}) from exc
        except ReservationMismatch as exc:
            raise ApiError.conflict(ErrorCode.IDEMPOTENCY_KEY_REUSED,
                                    "This reservation_id already holds different nights or was released") from exc
        except NotAHostBlock as exc:
            raise ApiError.forbidden("Reservation nights are freed by cancelling the reservation, not UNBLOCK") from exc
        except BlockNotFound as exc:
            raise ApiError.not_found(ErrorCode.NOT_FOUND, "No such availability block on this property",
                                     {"availability_id": req.availability_id, "reservation_id": req.reservation_id}) from exc

    def _query(self, req: AvailabilityRequest) -> dict[str, Any]:
        view = self.repo.query_availability(req.property_id, req.start_date, req.end_date)
        if view is None:
            raise self._not_found(req.property_id)
        blocked = [{k: b[k] for k in ("availability_id", "start_date", "end_date")} for b in view.blocks
                   if b["source"] == "HOST"]
        reserved = [{"start_date": b["start_date"], "end_date": b["end_date"]}  # no reservation ids for the public
                    for b in view.blocks if b["source"] == "RESERVATION"]
        return {"availability_version": view.version, "blocked": blocked, "reserved": reserved,
                "is_available": not view.taken_nights,
                "conflicting_nights": [n.isoformat() for n in view.taken_nights]}

    def _property(self, property_id: str) -> Property:
        prop = self.repo.get_property(property_id)
        if prop is None:
            raise self._not_found(property_id)
        return prop

    @staticmethod
    def _not_found(property_id: str) -> ApiError:
        return ApiError.not_found(ErrorCode.PROPERTY_NOT_FOUND, "No such property", {"property_id": property_id})
