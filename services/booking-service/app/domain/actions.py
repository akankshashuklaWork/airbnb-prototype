"""Host actions on a PENDING reservation: approve and decline (US-20 part B; REQ-BOOK-05/07/08/10).

APPROVE is a saga across two databases (docs/database-design.md 5, "saga-lite"):

    1. checks (owner, still PENDING, version)         - nothing written
    2. property-service RESERVE holds the nights       - the database guard: one row per property-night
         409 DATES_UNAVAILABLE -> this reservation becomes DECLINED, the host gets a 409
         property-service down -> 503, nothing changed
    3. ONE booking_db transaction: CONFIRMED + history + booking.approved + every overlapping PENDING -> DECLINED
         (+ their booking.declined events)
    4. if step 3 fails (a database error) the hold is KEPT: the reservation is still PENDING and the host's retry runs
         RESERVE again, which is idempotent per reservation and simply goes on (the documented crash row "after RESERVE,
         before the reservation commit"). Releasing here would be wrong: property-service never lets a released
         reservation_id reserve again, so the retry could never succeed. The nights are RELEASED only when the
         reservation turned out to be dead (declined, cancelled, expired): no retry will ever come for it.

DECLINE only touches booking_db. Both are idempotent on the Idempotency-Key, like the request endpoint.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, TypeVar

from api_contract import ApiError, ErrorCode
from event_contracts import make_envelope, validate_envelope
from platform_kit import PermanentError, TransientError

from ..repository.base import IdempotencyRecord, IdempotencyRepository, TransactionConflict
from ..repository.reads import ReservationReader, format_history, format_reservation
from ..repository.reservations import TransactionalReservations
from . import policy
from .ledger import AvailabilityLedger, DatesUnavailableError
from .security import Claims
from .worker import PropertyDirectory

log = logging.getLogger("booking-service")
_KEY_RE = re.compile(r"^[A-Za-z0-9._:-]{8,100}$")
AUTO_DECLINE_ACTOR = "system-auto-decline"
CONFLICT_REASON = "DATES_NO_LONGER_AVAILABLE"
MAX_TX_ATTEMPTS = 4  # MySQL may pick one of several concurrent host actions as a deadlock victim; it is simply run again
T = TypeVar("T")


class _NoLongerPending(Exception):
    """Inside the transaction the row was found changed (another approval, a decline, a cancel)."""

    def __init__(self, row: dict[str, Any] | None) -> None:
        self.row = row


class BookingActions:
    def __init__(
        self,
        repo: ReservationReader,
        transactions: TransactionalReservations,
        idempotency: IdempotencyRepository,
        directory: PropertyDirectory,
        ledger: AvailabilityLedger,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._repo, self._tx, self._idem, self._directory, self._ledger = repo, transactions, idempotency, directory, ledger
        self._now = now  # injectable, so tests can stand at 47 and 49 hours before check-in

    # ------------------------------------------------------------------------------------------------- approve
    def approve(
        self, claims: Claims, reservation_id: str, expected_version: int | None, idem_key: str | None
    ) -> dict[str, Any]:
        endpoint = "POST /bookings/approve"
        key = self._require_host_and_key(claims, idem_key)
        body_hash = _hash({"reservation_id": reservation_id, "expected_row_version": expected_version})
        replay = self._replay(key, endpoint, claims.sub, body_hash)
        if replay is not None:
            return replay

        row = self._owned_pending(claims, reservation_id, expected_version)
        prop = self._property(row["property_id"])
        check_in, check_out = row["check_in"], row["check_out"]
        try:
            self._ledger.reserve(row["property_id"], reservation_id, check_in, check_out)
        except DatesUnavailableError as exc:
            self._decline_for_conflict(claims, row)
            raise ApiError.conflict(
                ErrorCode.DATES_UNAVAILABLE,
                "These dates were taken by another booking; the request has been declined",
                {"conflicting_nights": exc.conflicting_nights},
            ) from exc
        except (TransientError, PermanentError) as exc:
            log.warning("RESERVE failed for %s: %s", reservation_id, exc)
            raise _dependency_down() from exc

        def confirm(tx) -> None:
            locked = tx.lock(reservation_id)
            if locked is None or locked["status"] != "PENDING" or _stale(locked, expected_version):
                raise _NoLongerPending(locked)
            trace = locked["trace_id"]
            tx.set_status(reservation_id, "CONFIRMED", changed_by=claims.sub, reason=None, trace_id=trace)
            tx.add_event("booking.approved", row["property_id"], _approved_event(locked, prop, claims.sub, trace))
            for other in tx.lock_overlapping_pending(row["property_id"], check_in, check_out, reservation_id):
                tx.set_status(
                    other["reservation_id"],
                    "DECLINED",
                    changed_by=AUTO_DECLINE_ACTOR,
                    reason=CONFLICT_REASON,
                    trace_id=other["trace_id"],
                )
                tx.add_event(
                    "booking.declined",
                    other["property_id"],
                    _declined_event(other, "DATES_NO_LONGER_AVAILABLE", CONFLICT_REASON, AUTO_DECLINE_ACTOR),
                )

        try:
            self._run(confirm)
        except _NoLongerPending as exc:
            self._release_if_dead(row)
            if exc.row is not None and exc.row["status"] == "PENDING":
                raise _stale_error(exc.row) from exc  # still PENDING, only the version moved: the host reloads and retries
            raise _changed(exc.row) from exc
        return self._finish(key, endpoint, claims.sub, body_hash, reservation_id)

    # ------------------------------------------------------------------------------------------------- decline
    def decline(self, claims: Claims, reservation_id: str, reason: str | None, idem_key: str | None) -> dict[str, Any]:
        endpoint = "POST /bookings/decline"
        key = self._require_host_and_key(claims, idem_key)
        body_hash = _hash({"reservation_id": reservation_id, "reason": reason})
        replay = self._replay(key, endpoint, claims.sub, body_hash)
        if replay is not None:
            return replay

        self._owned_pending(claims, reservation_id, None)

        def decline_it(tx) -> None:
            locked = tx.lock(reservation_id)
            if locked is None or locked["status"] != "PENDING":
                raise _NoLongerPending(locked)
            tx.set_status(
                reservation_id,
                "DECLINED",
                changed_by=claims.sub,
                reason=reason or "HOST_DECLINED",
                trace_id=locked["trace_id"],
            )
            tx.add_event(
                "booking.declined", locked["property_id"], _declined_event(locked, "HOST_DECLINED", reason, claims.sub)
            )

        try:
            self._run(decline_it)
        except _NoLongerPending as exc:
            raise _changed(exc.row) from exc
        self._release_if_dead(self._repo.get_reservation(reservation_id) or {})  # a failed approve may have left a hold
        return self._finish(key, endpoint, claims.sub, body_hash, reservation_id)

    # ------------------------------------------------------------------------------------------------- cancel
    def cancel(self, claims: Claims, reservation_id: str, reason: str | None, idem_key: str | None) -> dict[str, Any]:
        endpoint = "POST /bookings/cancel"
        if claims.role not in ("guest", "host"):
            raise ApiError.forbidden("Only the guest or the host can cancel")
        key = self._require_key(idem_key)
        reason = (reason or "").strip() or None
        body_hash = _hash({"reservation_id": reservation_id, "reason": reason})

        seen = self._idem.get(key, endpoint, claims.sub)
        if seen is not None:
            if seen.request_hash != body_hash:
                raise ApiError.conflict(
                    ErrorCode.IDEMPOTENCY_KEY_REUSED, "This Idempotency-Key was already used for a different request"
                )
            if seen.response_body.get("release_pending"):  # cancelled, but freeing the nights failed last time: finish it
                return self._release_and_finish(key, endpoint, claims.sub, body_hash, seen.response_body)
            return seen.response_body

        row = self._repo.get_reservation(reservation_id)
        if row is None:
            raise ApiError.not_found(ErrorCode.RESERVATION_NOT_FOUND, "No such reservation")
        mine = row["guest_id"] if claims.role == "guest" else row["host_id"]
        if mine != claims.sub:
            raise ApiError.forbidden("This reservation is not yours", ErrorCode.NOT_OWNER)
        previous = row["status"]
        if previous not in ("PENDING", "CONFIRMED"):
            raise _changed(row)
        if claims.role == "host":
            if previous != "CONFIRMED":
                raise ApiError.conflict(
                    ErrorCode.INVALID_STATE_TRANSITION,
                    "A pending request is declined, not cancelled",
                    {"current_status": previous},
                )
            if not reason:
                raise ApiError.unprocessable(
                    ErrorCode.REASON_REQUIRED, "A host must give a reason to cancel a confirmed stay"
                )
        elif previous == "CONFIRMED" and not policy.guest_may_cancel_confirmed(row["check_in"], self._now()):
            raise ApiError.unprocessable(
                ErrorCode.CANCELLATION_WINDOW_CLOSED,
                f"A confirmed stay can be cancelled until {policy.CANCELLATION_WINDOW_HOURS} hours before check-in",
                {
                    "window_hours": policy.CANCELLATION_WINDOW_HOURS,
                    "hours_left": round(policy.hours_until_check_in(row["check_in"], self._now()), 1),
                },
            )

        def cancel_it(tx) -> None:
            locked = tx.lock(reservation_id)
            if locked is None or locked["status"] != previous:  # approved, declined or cancelled while we were checking
                raise _NoLongerPending(locked)
            tx.set_status(
                reservation_id,
                "CANCELLED",
                changed_by=claims.sub,
                reason=reason,
                trace_id=locked["trace_id"],
                cancelled_by=claims.role,
                cancellation_reason=reason,
            )
            tx.add_event(
                "booking.cancelled",
                locked["property_id"],
                _cancelled_event(locked, previous, claims.role, reason, claims.sub),
            )

        try:
            self._run(cancel_it)
        except _NoLongerPending as exc:
            raise _changed(exc.row) from exc

        if previous == "CONFIRMED":
            # The cancellation is committed. Remember that BEFORE freeing the nights, so that if property-service is down
            # the same request can be repeated and will only finish the release (it must not run a second cancellation).
            pending = {"reservation_id": reservation_id, "property_id": row["property_id"], "release_pending": True}
            self._idem.save(key, endpoint, claims.sub, IdempotencyRecord(body_hash, 202, pending))
            return self._release_and_finish(key, endpoint, claims.sub, body_hash, pending)
        self._release_if_dead(
            self._repo.get_reservation(reservation_id) or {}
        )  # a PENDING one may hold nights after a failed approve
        return self._finish(key, endpoint, claims.sub, body_hash, reservation_id)

    def _release_and_finish(
        self, key: str, endpoint: str, actor: str, body_hash: str, pending: dict[str, Any]
    ) -> dict[str, Any]:
        try:
            self._ledger.release(pending["property_id"], pending["reservation_id"])
        except (TransientError, PermanentError) as exc:
            log.warning("cancelled %s but RELEASE failed: %s", pending["reservation_id"], exc)
            raise ApiError.unavailable(
                ErrorCode.DEPENDENCY_UNAVAILABLE,
                "The reservation is cancelled, but freeing its nights failed. Repeat the same request to finish.",
            ) from exc
        row = self._repo.get_reservation(pending["reservation_id"])
        assert row is not None
        data = {
            **format_reservation(row),
            "history": [format_history(h) for h in self._repo.get_history(pending["reservation_id"])],
        }
        self._idem.update(key, endpoint, actor, IdempotencyRecord(body_hash, 200, data))
        return data

    # ------------------------------------------------------------------------------------------------- helpers
    @staticmethod
    def _require_host_and_key(claims: Claims, idem_key: str | None) -> str:
        if claims.role != "host":
            raise ApiError.forbidden("Only the host can do this")
        return BookingActions._require_key(idem_key)

    @staticmethod
    def _require_key(idem_key: str | None) -> str:
        if not idem_key or not _KEY_RE.match(idem_key):
            raise ApiError.unprocessable(
                ErrorCode.VALIDATION_ERROR, "Idempotency-Key header is required (8 to 100 letters, digits, . _ : -)"
            )
        return idem_key

    def _replay(self, key: str, endpoint: str, actor: str, body_hash: str) -> dict[str, Any] | None:
        seen = self._idem.get(key, endpoint, actor)
        if seen is None:
            return None
        if seen.request_hash != body_hash:
            raise ApiError.conflict(
                ErrorCode.IDEMPOTENCY_KEY_REUSED, "This Idempotency-Key was already used for a different request"
            )
        return seen.response_body

    def _owned_pending(self, claims: Claims, reservation_id: str, expected_version: int | None) -> dict[str, Any]:
        row = self._repo.get_reservation(reservation_id)
        if row is None:
            raise ApiError.not_found(ErrorCode.RESERVATION_NOT_FOUND, "No such reservation")
        if row["host_id"] != claims.sub:
            raise ApiError.forbidden("This reservation is not for your listing", ErrorCode.NOT_OWNER)
        if row["status"] != "PENDING":
            raise _changed(row)
        if _stale(row, expected_version):
            raise _stale_error(row)
        return row

    def _property(self, property_id: str):
        try:
            prop = self._directory.get_property(property_id)
        except (TransientError, PermanentError) as exc:
            raise _dependency_down() from exc
        if prop is None:
            raise ApiError.not_found(ErrorCode.PROPERTY_NOT_FOUND, "The listing no longer exists")
        return prop

    def _decline_for_conflict(self, claims: Claims, row: dict[str, Any]) -> None:
        """RESERVE said the nights are taken: this request can never succeed, so it is declined now."""

        def decline_it(tx) -> None:
            locked = tx.lock(row["reservation_id"])
            if locked is None or locked["status"] != "PENDING":
                return  # already handled (for instance auto-declined by the booking that took the nights)
            tx.set_status(
                row["reservation_id"], "DECLINED", changed_by=claims.sub, reason=CONFLICT_REASON, trace_id=locked["trace_id"]
            )
            tx.add_event(
                "booking.declined",
                locked["property_id"],
                _declined_event(locked, "DATES_NO_LONGER_AVAILABLE", CONFLICT_REASON, claims.sub),
            )

        self._run(decline_it)

    def _run(self, work: Callable[[Any], T]) -> T:
        """Run `work` in one transaction. If MySQL picked it as a deadlock victim, it was rolled back whole: run it again."""
        for attempt in range(1, MAX_TX_ATTEMPTS + 1):
            try:
                with self._tx.transaction() as tx:
                    return work(tx)
            except TransactionConflict:
                if attempt == MAX_TX_ATTEMPTS:
                    raise
                log.warning("host action hit a lock conflict (attempt %d); retrying", attempt)
                time.sleep(0.02 * attempt)
        raise AssertionError("unreachable")

    def _release_if_dead(self, row: dict[str, Any]) -> None:
        """Free the nights only if this reservation can never be confirmed (a PENDING one keeps them for the retry, a
        CONFIRMED one is a real stay)."""
        if not row:
            return
        try:
            now = self._repo.get_reservation(row["reservation_id"])
            if now is not None and now["status"] in ("PENDING", "CONFIRMED"):
                return
            self._ledger.release(row["property_id"], row["reservation_id"])
        except Exception as exc:  # noqa: BLE001 - best effort; an orphan hold is over-restrictive, never a double booking
            log.error("could not RELEASE nights of %s: %s", row["reservation_id"], exc)

    def _finish(self, key: str, endpoint: str, actor: str, body_hash: str, reservation_id: str) -> dict[str, Any]:
        row = self._repo.get_reservation(reservation_id)
        assert row is not None
        data = {**format_reservation(row), "history": [format_history(h) for h in self._repo.get_history(reservation_id)]}
        self._idem.save(key, endpoint, actor, IdempotencyRecord(body_hash, 200, data))
        return data


# ------------------------------------------------------------------------------------------------- module helpers
def _hash(body: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def _stale(row: dict[str, Any], expected: int | None) -> bool:
    return expected is not None and int(row["row_version"]) != expected


def _stale_error(row: dict[str, Any]) -> ApiError:
    return ApiError.conflict(
        ErrorCode.STALE_VERSION,
        "The reservation changed since you read it; reload it",
        {"current_version": int(row["row_version"])},
    )


def _changed(row: dict[str, Any] | None) -> ApiError:
    status = row["status"] if row else "UNKNOWN"
    return ApiError.conflict(
        ErrorCode.INVALID_STATE_TRANSITION, f"This reservation is {status}, not PENDING", {"current_status": status}
    )


def _dependency_down() -> ApiError:
    return ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Property service unavailable; nothing changed, retry")


def _declined_event(row: dict[str, Any], code: str, reason: str | None, actor: str) -> dict[str, Any]:
    payload = {
        "reservation_id": row["reservation_id"],
        "property_id": row["property_id"],
        "guest_id": row["guest_id"],
        "host_id": row["host_id"],
        "check_in": row["check_in"].isoformat(),
        "check_out": row["check_out"].isoformat(),
        "reason_code": code,
    }
    if reason:
        payload["reason"] = reason
    return _envelope("booking.declined", row, payload, actor)


def _approved_event(row: dict[str, Any], prop, actor: str, trace_id: str) -> dict[str, Any]:
    price = row["price_breakdown"]
    price = json.loads(price) if isinstance(price, str) else price
    payload = {
        "reservation_id": row["reservation_id"],
        "property_id": row["property_id"],
        "host_id": row["host_id"],
        "guest_id": row["guest_id"],
        "check_in": row["check_in"].isoformat(),
        "check_out": row["check_out"].isoformat(),
        "guest_count": int(row["guest_count"]),
        "total": float(price["total"]),
        "nights": int(price["nights"]),
        "city": prop.city or "unknown",
        "instant_book": bool(prop.instant_book),
        "approved_by": actor,
    }
    return _envelope("booking.approved", row, payload, actor, trace_id)


def _cancelled_event(row: dict[str, Any], previous: str, by: str, reason: str | None, actor: str) -> dict[str, Any]:
    payload = {
        "reservation_id": row["reservation_id"],
        "property_id": row["property_id"],
        "guest_id": row["guest_id"],
        "host_id": row["host_id"],
        "check_in": row["check_in"].isoformat(),
        "check_out": row["check_out"].isoformat(),
        "previous_status": previous,
        "cancelled_by": by,
        "nights_released": previous == "CONFIRMED",
    }
    if reason:
        payload["cancellation_reason"] = reason
    return _envelope(
        "booking.cancelled", row, payload, actor, idempotency_key=f"booking.cancelled-{row['reservation_id']}-{previous}"
    )


def _envelope(
    topic: str,
    row: dict[str, Any],
    payload: dict[str, Any],
    actor: str,
    trace_id: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    envelope = make_envelope(
        topic,
        "reservation",
        row["reservation_id"],
        payload,
        actor_id=actor,
        idempotency_key=idempotency_key or f"{topic}-{row['reservation_id']}",
        trace_id=trace_id or row["trace_id"],
    )
    validate_envelope(envelope, topic)  # a bad event must fail inside the transaction, before anything is saved
    return envelope
