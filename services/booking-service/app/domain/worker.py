"""The booking-worker's decision for one `booking.requested` message (US-19; REQ-BOOK-03/04/11, BR-02 instant-book).

    ai approval (if ai_task_id) -> property exists, ACTIVE, capacity -> not a duplicate request -> dates

For a normal listing the dates are only CHECKED and the reservation waits for the host (`PENDING`, `booking.pending`): no
night is held until the host approves. For an INSTANT-BOOK listing the host said yes in advance, so the worker asks
property-service to HOLD the nights (RESERVE, the database guard: one row per property-night) and, if that succeeds,
saves `CONFIRMED` + `booking.approved` (approved_by "system-instant-book") at once; if the nights are taken it saves
`REJECTED` (DATES_UNAVAILABLE). RESERVE is the only judge: whoever holds the nights first wins, however many requests
arrive at the same moment.

Every path ends in ONE saved outcome (reservation + history + outbox event + processed_events marker, one transaction).
A rejection is a business answer, not a failure: it is saved and published like any other result. If saving fails after a
successful RESERVE the hold is kept: the message is retried, RESERVE is idempotent per reservation, and it simply goes on.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Protocol

from event_contracts import make_envelope, validate_envelope
from platform_kit import PermanentError

from ..repository.reservations import Outcome, ReservationRepository
from .ledger import AvailabilityLedger, DatesUnavailableError
from .pricing import price_breakdown

TOPIC_PENDING = "booking.pending"
TOPIC_APPROVED = "booking.approved"
INSTANT_BOOK_ACTOR = "system-instant-book"
TOPIC_REJECTED = "booking.rejected"
WORKER_ACTOR = "svc-booking-worker"
CONSUMER_GROUP = "booking-worker"
UNKNOWN_HOST = "unknown"  # a rejected request for a property that does not exist has no host


class PropertyInfo:
    def __init__(
        self,
        property_id: str,
        host_id: str,
        status: str,
        capacity: int,
        nightly_price: Decimal,
        cleaning_fee: Decimal,
        instant_book: bool = False,
        city: str = "",
    ) -> None:
        self.property_id, self.host_id, self.status, self.capacity = property_id, host_id, status, capacity
        self.nightly_price, self.cleaning_fee, self.instant_book = nightly_price, cleaning_fee, instant_book
        self.city = city


class PropertyDirectory(Protocol):
    """What the worker needs from property-service. Raise TransientError when it cannot answer (retried, then DLQ)."""

    def get_property(self, property_id: str) -> PropertyInfo | None:
        """None means 'no such property' (a business answer); an outage must raise instead."""

    def dates_available(self, property_id: str, check_in: date, check_out: date) -> bool: ...


class BookingWorker:
    def __init__(
        self,
        repo: ReservationRepository,
        directory: PropertyDirectory,
        consumer_group: str = CONSUMER_GROUP,
        ledger: AvailabilityLedger | None = None,
    ) -> None:
        self._repo = repo
        self._directory = directory
        self._ledger = ledger  # without one, an instant-book listing is treated like any other (PENDING)
        self.consumer_group = consumer_group

    def handle(self, envelope: dict[str, Any], msg: Any = None) -> None:  # the MessageProcessor handler signature
        p, trace_id, key = envelope["payload"], envelope["trace_id"], envelope["idempotency_key"]
        try:
            check_in, check_out = date.fromisoformat(p["check_in"]), date.fromisoformat(p["check_out"])
        except ValueError as exc:
            raise PermanentError(f"unreadable dates: {exc}") from exc
        nights = (check_out - check_in).days
        if not 1 <= nights <= 30:  # the API already refuses these; the worker does not trust it blindly
            raise PermanentError(f"stay of {nights} nights is outside 1 to 30")

        ctx = _Ctx(p, check_in, check_out, key, trace_id)
        outcome = self._decide(ctx, nights)
        self._repo.save_outcome(outcome, self.consumer_group)  # False = duplicate delivery: already saved, nothing to do

    # ------------------------------------------------------------------------------------------------ decision
    def _decide(self, c: _Ctx, nights: int) -> Outcome:
        p = c.payload
        if p.get("ai_task_id") and not self._repo.has_ai_approval(p["ai_task_id"], p["property_id"]):
            return self._rejected(
                c, UNKNOWN_HOST, "INVALID_AI_APPROVAL", "This recommendation has not been approved by a person"
            )

        prop = self._directory.get_property(p["property_id"])
        if prop is None:
            return self._rejected(c, UNKNOWN_HOST, "PROPERTY_NOT_FOUND", "This listing does not exist")
        if prop.status != "ACTIVE":
            return self._rejected(c, prop.host_id, "PROPERTY_INACTIVE", "This listing is not accepting bookings")
        if p["guest_count"] > prop.capacity:
            return self._rejected(c, prop.host_id, "CAPACITY_EXCEEDED", f"This place fits {prop.capacity} guests")
        if self._repo.guest_has_overlapping_reservation(p["guest_id"], p["property_id"], c.check_in, c.check_out, c.key):
            return self._rejected(c, prop.host_id, "DUPLICATE_REQUEST", "You already have a request for these dates")
        price = price_breakdown(nights, prop.nightly_price, prop.cleaning_fee)
        if prop.instant_book and self._ledger is not None:
            try:  # the host said yes in advance: hold the nights now, and the first request to hold them wins
                self._ledger.reserve(p["property_id"], p["reservation_id"], c.check_in, c.check_out)
            except DatesUnavailableError:
                return self._rejected(c, prop.host_id, "DATES_UNAVAILABLE", "These dates are not available")
            event = {
                **_base(p, c),
                "host_id": prop.host_id,
                "guest_count": p["guest_count"],
                "total": price["total"],
                "nights": nights,
                "city": prop.city or "unknown",
                "instant_book": True,
                "approved_by": INSTANT_BOOK_ACTOR,
            }
            return self._outcome(c, prop.host_id, price, "CONFIRMED", "INSTANT_BOOK", TOPIC_APPROVED, event)
        if not self._directory.dates_available(p["property_id"], c.check_in, c.check_out):
            return self._rejected(c, prop.host_id, "DATES_UNAVAILABLE", "These dates are not available")

        event = {
            **_base(p, c),
            "host_id": prop.host_id,
            "guest_count": p["guest_count"],
            "price_breakdown": price,
            "status": "PENDING",
        }
        return self._outcome(c, prop.host_id, price, "PENDING", None, TOPIC_PENDING, event)

    def _rejected(self, c: _Ctx, host_id: str, code: str, reason: str) -> Outcome:
        event = {**_base(c.payload, c), "reason_code": code, "reason": reason}
        return self._outcome(c, host_id, {}, "REJECTED", code, TOPIC_REJECTED, event)

    def _outcome(
        self, c: _Ctx, host_id: str, price: dict, status: str, reason: str | None, topic: str, payload: dict
    ) -> Outcome:
        rid = c.payload["reservation_id"]
        envelope = make_envelope(
            topic,
            "reservation",
            rid,
            payload,
            actor_id=WORKER_ACTOR,
            idempotency_key=f"{topic}-{rid}",
            trace_id=c.trace_id,
        )
        validate_envelope(envelope, topic)  # a bad event must fail here, before anything is saved
        p = c.payload
        return Outcome(
            reservation_id=rid,
            property_id=p["property_id"],
            guest_id=p["guest_id"],
            host_id=host_id,
            check_in=c.check_in,
            check_out=c.check_out,
            guest_count=p["guest_count"],
            price_breakdown=price,
            status=status,
            reason=reason,
            guest_message=p.get("guest_message"),
            ai_task_id=p.get("ai_task_id"),
            idempotency_key=c.key,
            trace_id=c.trace_id,
            event_topic=topic,
            event=envelope,
        )


class _Ctx:
    def __init__(self, payload: dict[str, Any], check_in: date, check_out: date, key: str, trace_id: str) -> None:
        self.payload, self.check_in, self.check_out, self.key, self.trace_id = payload, check_in, check_out, key, trace_id


def _base(p: dict[str, Any], c: _Ctx) -> dict[str, Any]:
    return {
        "reservation_id": p["reservation_id"],
        "property_id": p["property_id"],
        "guest_id": p["guest_id"],
        "check_in": c.check_in.isoformat(),
        "check_out": c.check_out.isoformat(),
    }
