from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from api_contract import ApiError, ErrorCode
from event_contracts import make_envelope
from platform_kit import PermanentError, TransientError

from ..models.waitlist import WaitlistJoinRequest
from ..repository.waitlist import (
    WaitlistAlreadyExists,
    WaitlistConflict,
    WaitlistIdempotencyConflict,
    WaitlistNotFound,
    WaitlistRepository,
)
from .ledger import AvailabilityLedger
from .security import Claims
from .worker import PropertyDirectory

OFFER_WINDOW = timedelta(minutes=15)
def _unavailable(message: str) -> ApiError:
    return ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, message)


def _event_trace_id(entry: dict[str, Any]) -> str:
    return entry.get("offer_trace_id") or entry.get("trace_id") or f"trace-{uuid.uuid4()}"


def _public_entry(entry: dict[str, Any]) -> dict[str, Any]:
    result = {
        key: entry.get(key)
        for key in (
            "waitlist_id",
            "property_id",
            "check_in",
            "check_out",
            "guest_count",
            "status",
            "joined_at",
            "offer_expires_at",
            "offer_reservation_id",
            "position",
        )
    }
    if "position" not in entry:
        result.pop("position")
    for key in ("check_in", "check_out"):
        if hasattr(result[key], "isoformat"):
            result[key] = result[key].isoformat()
    for key in ("joined_at", "offer_expires_at"):
        value = result[key]
        if isinstance(value, datetime):
            if value.tzinfo is None:
                value = value.replace(tzinfo=UTC)
            result[key] = value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    return result


class WaitlistService:
    def __init__(
        self,
        repository: WaitlistRepository,
        directory: PropertyDirectory,
        ledger: AvailabilityLedger,
        now: Callable[[], datetime] | None = None,
    ) -> None:
        self._repository, self._directory, self._ledger = repository, directory, ledger
        self._now = now or (lambda: datetime.now(UTC))

    def join(self, claims: Claims, body: WaitlistJoinRequest, trace_id: str) -> dict[str, Any]:
        if claims.role != "guest":
            raise ApiError.forbidden("Only guests can join a waitlist")
        try:
            property_info = self._directory.get_property(body.property_id)
            if property_info is None or property_info.status != "ACTIVE":
                raise ApiError.not_found(ErrorCode.PROPERTY_NOT_FOUND, "No active property matches this id")
            if body.guest_count > property_info.capacity:
                raise ApiError.unprocessable(ErrorCode.VALIDATION_ERROR, "guest_count exceeds property capacity")
            if self._directory.dates_available(body.property_id, body.check_in, body.check_out):
                raise ApiError.unprocessable(
                    ErrorCode.VALIDATION_ERROR, "These dates are available; submit a booking request instead"
                )
        except ApiError:
            raise
        except (TransientError, PermanentError) as exc:
            raise _unavailable("Property availability could not be checked") from exc

        waitlist_id = "waitlist-" + str(uuid.uuid4())
        entry = {
            "waitlist_id": waitlist_id,
            "property_id": body.property_id,
            "guest_id": claims.sub,
            "check_in": body.check_in,
            "check_out": body.check_out,
            "guest_count": body.guest_count,
            "trace_id": trace_id,
        }
        event_type = "waitlist.joined"
        envelope = make_envelope(
            event_type,
            "waitlist_entry",
            waitlist_id,
            {
                "waitlist_id": waitlist_id,
                "property_id": body.property_id,
                "guest_id": claims.sub,
                "check_in": body.check_in.isoformat(),
                "check_out": body.check_out.isoformat(),
            },
            actor_id=claims.sub,
            idempotency_key=f"{event_type}-{waitlist_id}",
            trace_id=trace_id,
        )
        try:
            return _public_entry(self._repository.join(entry, envelope))
        except WaitlistAlreadyExists as exc:
            raise ApiError.conflict(
                ErrorCode.ALREADY_ON_WAITLIST, "You are already on the waitlist for these dates"
            ) from exc

    def by_guest(self, claims: Claims, page: int, page_size: int) -> dict[str, Any]:
        if claims.role != "guest":
            raise ApiError.forbidden("Only guests can view a waitlist")
        result = self._repository.by_guest(claims.sub, page, page_size)
        return {**result, "entries": [_public_entry(entry) for entry in result["entries"]]}

    def leave(self, claims: Claims, waitlist_id: str) -> dict[str, Any]:
        if claims.role != "guest":
            raise ApiError.forbidden("Only guests can leave a waitlist")
        try:
            entry = self._repository.leave(waitlist_id, claims.sub)
        except WaitlistNotFound as exc:
            raise ApiError.not_found(ErrorCode.WAITLIST_NOT_FOUND, "No waitlist entry matches this id") from exc
        except PermissionError as exc:
            raise ApiError.forbidden("This waitlist entry belongs to another guest", ErrorCode.NOT_OWNER) from exc
        except WaitlistConflict as exc:
            raise ApiError.conflict(ErrorCode.INVALID_STATE_TRANSITION, str(exc)) from exc
        if entry["status"] == "RELEASING":
            self._release(entry)
            entry = self._repository.get(waitlist_id) or entry
        return _public_entry(entry)

    def accept(self, claims: Claims, waitlist_id: str, key: str, trace_id: str) -> dict[str, Any]:
        if claims.role != "guest":
            raise ApiError.forbidden("Only guests can accept a waitlist offer")
        entry = self._repository.get(waitlist_id)
        if entry is None:
            raise ApiError.not_found(ErrorCode.WAITLIST_NOT_FOUND, "No waitlist entry matches this id")
        if entry["guest_id"] != claims.sub:
            raise ApiError.forbidden("This waitlist entry belongs to another guest", ErrorCode.NOT_OWNER)
        reservation_id = entry.get("offer_reservation_id")
        if reservation_id is None:
            raise ApiError.conflict(ErrorCode.INVALID_STATE_TRANSITION, "This entry has no active offer")
        request = {
            "reservation_id": reservation_id,
            "guest_id": claims.sub,
            "property_id": entry["property_id"],
            "check_in": entry["check_in"].isoformat(),
            "check_out": entry["check_out"].isoformat(),
            "guest_count": entry["guest_count"],
        }
        event_type = "booking.requested"
        envelope = make_envelope(
            event_type,
            "reservation",
            reservation_id,
            request,
            actor_id=claims.sub,
            idempotency_key=f"waitlist-booking-request-{waitlist_id}",
            trace_id=trace_id,
        )
        try:
            accepted = self._repository.accept(waitlist_id, claims.sub, key, self._now(), envelope)
        except WaitlistNotFound as exc:
            raise ApiError.not_found(ErrorCode.WAITLIST_NOT_FOUND, "No waitlist entry matches this id") from exc
        except PermissionError as exc:
            raise ApiError.forbidden("This waitlist entry belongs to another guest", ErrorCode.NOT_OWNER) from exc
        except WaitlistIdempotencyConflict as exc:
            raise ApiError.conflict(
                ErrorCode.IDEMPOTENCY_KEY_REUSED,
                "This Idempotency-Key was already used for a different waitlist offer",
            ) from exc
        except WaitlistConflict as exc:
            raise ApiError.conflict(ErrorCode.INVALID_STATE_TRANSITION, str(exc)) from exc
        if accepted["status"] == "RELEASING":
            self._release(accepted)
            raise ApiError.conflict(ErrorCode.INVALID_STATE_TRANSITION, "This offer has expired")
        return {"reservation_id": reservation_id, "status": "PROCESSING"}

    def _release(self, entry: dict[str, Any]) -> None:
        offer_id = entry.get("offer_reservation_id")
        if offer_id:
            try:
                self._ledger.release(entry["property_id"], offer_id)
            except (TransientError, PermanentError) as exc:
                raise _unavailable("The offer hold could not be released; it will be retried") from exc
        event = None
        if entry.get("offer_release_target") == "EXPIRED":
            event_type = "waitlist.expired"
            event = make_envelope(
                event_type,
                "waitlist_entry",
                entry["waitlist_id"],
                {
                    "waitlist_id": entry["waitlist_id"],
                    "property_id": entry["property_id"],
                    "guest_id": entry["guest_id"],
                    "reason": entry.get("offer_release_reason") or "OFFER_TIMEOUT",
                },
                actor_id="waitlist-worker",
                idempotency_key=f"{event_type}-{entry['waitlist_id']}-{offer_id}",
                trace_id=_event_trace_id(entry),
            )
        finished = self._repository.finish_release(entry["waitlist_id"], offer_id or "", event)
        if finished is None:
            raise ApiError.conflict(ErrorCode.INVALID_STATE_TRANSITION, "The waitlist offer changed while releasing")
