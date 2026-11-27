"""Business rules for POST /bookings/request (US-19 part 1).

The API does NOT create the reservation. It validates the request, publishes `booking.requested` and answers 202;
the booking-worker (part 2) creates the row. Why: the worker is the single writer per property (Kafka key = property_id),
so requests for one property are handled one at a time and the availability ledger decides who gets the nights.

Retry safety: the reservation_id is derived from (guest, Idempotency-Key), so a retry after a lost response produces
the SAME event, which the worker's idempotency check drops. We publish BEFORE saving the idempotency row: if we saved
first and the publish failed, a replay would say "202" about an event that was never sent.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import uuid
from collections.abc import Callable
from datetime import date
from typing import Any, Protocol

from api_contract import ApiError, ErrorCode
from event_contracts import EnvelopeError, make_envelope

from ..models.booking import BookingRequest
from ..repository.base import IdempotencyRecord, IdempotencyRepository
from .security import Claims

log = logging.getLogger("booking-service")

ENDPOINT = "POST /bookings/request"
TOPIC = "booking.requested"
_NAMESPACE = uuid.UUID("6f1d3c52-0b0e-4c8a-9a39-5f0c7b2f4a10")  # fixed: makes reservation ids reproducible
_KEY_RE = re.compile(r"^[A-Za-z0-9._:-]{8,100}$")


class Publisher(Protocol):  # platform_kit.ValidatingProducer satisfies this
    def publish(self, topic: str, envelope: dict[str, Any], *, key: str | None = None, flush: bool = False) -> None: ...


class BookingService:
    def __init__(self, repo: IdempotencyRepository, get_publisher: Callable[[], Publisher]) -> None:
        self._repo = repo
        self._get_publisher = get_publisher  # a function, so importing the app never needs Kafka

    def request_booking(self, claims: Claims, idem_key: str | None, body: BookingRequest, trace_id: str) -> dict[str, Any]:
        if claims.role != "guest":
            raise ApiError.forbidden("Only guests can request a reservation")
        if not idem_key or not _KEY_RE.match(idem_key):
            raise ApiError.unprocessable(
                ErrorCode.VALIDATION_ERROR, "Idempotency-Key header is required (8 to 100 letters, digits, . _ : -)"
            )

        request_hash = hashlib.sha256(json.dumps(body.model_dump(mode="json"), sort_keys=True).encode()).hexdigest()
        seen = self._repo.get(idem_key, ENDPOINT, claims.sub)
        if seen is not None:
            return self._replay(seen, request_hash)

        # Date-dependent validation applies only to new requests; accepted retries must still replay tomorrow.
        if body.check_in < date.today():
            raise ApiError.unprocessable(ErrorCode.VALIDATION_ERROR, "check_in cannot be in the past")

        reservation_id = "reservation-" + str(uuid.uuid5(_NAMESPACE, f"{claims.sub}:{idem_key}"))
        payload = {
            "reservation_id": reservation_id,
            "guest_id": claims.sub,
            **body.model_dump(mode="json", exclude_none=True),
        }
        envelope = make_envelope(
            TOPIC, "reservation", reservation_id, payload,
            actor_id=claims.sub, idempotency_key=f"booking-request-{idem_key}", trace_id=trace_id,
        )
        try:
            self._get_publisher().publish(TOPIC, envelope, key=body.property_id, flush=True)
        except EnvelopeError as exc:  # the client's data does not satisfy the event contract
            raise ApiError.unprocessable(ErrorCode.VALIDATION_ERROR, f"Invalid booking request: {exc}") from exc
        except Exception as exc:  # noqa: BLE001 - any broker failure means "not sent": 503, nothing saved, safe to retry
            log.warning("could not publish %s: %s", TOPIC, exc)
            raise ApiError.unavailable(
                ErrorCode.EVENT_BUS_UNAVAILABLE, "Booking system busy; nothing was saved, retry"
            ) from exc

        data = {"reservation_id": reservation_id, "status": "PROCESSING", "idempotency_key": idem_key}
        if not self._repo.save(idem_key, ENDPOINT, claims.sub, IdempotencyRecord(request_hash, 202, data)):
            # a parallel request with the same key saved first; its answer is the one to give
            winner = self._repo.get(idem_key, ENDPOINT, claims.sub)
            if winner is not None:
                return self._replay(winner, request_hash)
        return data

    @staticmethod
    def _replay(seen: IdempotencyRecord, request_hash: str) -> dict[str, Any]:
        if seen.request_hash != request_hash:
            raise ApiError.conflict(
                ErrorCode.IDEMPOTENCY_KEY_REUSED, "This Idempotency-Key was already used for a different request"
            )
        return seen.response_body
