"""Builds the risk agent's input from events (brief 7.1; replaces the synthetic seed for real properties).

Consumes booking.pending, booking.approved, booking.declined, booking.cancelled and review.created. Each event is stored
as a small fact keyed by its reservation or review id (an upsert, so a redelivered or out-of-order event changes nothing
twice), then the figures are recomputed from the stored facts. The only call out of the process is to the review service,
for the text of a new review.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, Protocol

from platform_kit import PermanentError, TransientError

from .rules import complaint_in, compute_features, low_cleanliness_score
from .store import FeatureStore, parse_time

TOPICS = ["booking.pending", "booking.approved", "booking.declined", "booking.cancelled", "review.created"]


class ReviewReader(Protocol):
    def read(self, review_id: str) -> dict[str, Any]: ...


class HttpReviewReader:
    def __init__(self, base_url: str, *, timeout: float = 3.0, client=None):
        import httpx

        self.client = client or httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)

    def read(self, review_id: str) -> dict[str, Any]:
        import httpx

        try:
            response = self.client.post("/reviews/get", json={"review_id": review_id})
        except httpx.TransportError as exc:
            raise TransientError(f"review-service unreachable: {type(exc).__name__}") from exc
        if response.status_code in (429,) or response.status_code >= 500:
            raise TransientError(f"review-service answered {response.status_code}")
        if response.status_code == 404:
            raise PermanentError(f"review {review_id} does not exist")
        if response.status_code != 200:
            raise PermanentError(f"review-service refused the read: {response.status_code}")
        try:
            data = response.json()["data"]
            if not isinstance(data, dict):
                raise TypeError("review is not an object")
            return data
        except (ValueError, KeyError, TypeError) as exc:
            raise PermanentError("review-service returned an unreadable review") from exc


class FeatureBuilder:
    def __init__(
        self, store: FeatureStore, reviews: ReviewReader, clock: Callable[[], datetime] = lambda: datetime.now(UTC)
    ):
        self.store, self.reviews, self.clock = store, reviews, clock

    def handle(self, envelope: dict[str, Any], msg: Any = None) -> None:
        event_type, payload = envelope["event_type"], envelope["payload"]
        at = parse_time(envelope["timestamp"])
        property_id, host_id = payload.get("property_id"), payload.get("host_id")
        if event_type == "review.created":
            review = self.reviews.read(payload["review_id"])
            self.store.upsert_review(payload["review_id"], {
                "review_id": payload["review_id"], "property_id": property_id, "host_id": host_id,
                "rating": payload.get("rating"), "complaint": complaint_in(review.get("review_text"))
                or low_cleanliness_score(review.get("categories")), "created_at": at,
            })
        else:
            reservation_id = payload["reservation_id"]
            base = {"reservation_id": reservation_id, "property_id": property_id}
            if event_type == "booking.pending":
                fields = {"requested_at": at}
            elif event_type == "booking.approved":
                fields = {"decision": "APPROVED", "decided_at": at, "instant_book": bool(payload.get("instant_book"))}
            elif event_type == "booking.declined":
                fields = {"decision": "DECLINED", "decided_at": at, "reason_code": payload.get("reason_code")}
            elif event_type == "booking.cancelled":
                fields = {"cancelled_by": payload.get("cancelled_by"), "previous_status": payload.get("previous_status"),
                          "cancelled_at": at}
            else:
                return
            self.store.upsert_reservation(reservation_id, {**base, **({"host_id": host_id} if host_id else {}), **fields})
        if not isinstance(property_id, str) or not isinstance(host_id, str):
            return  # booking.pending and the others carry both; a bare event cannot name a host
        self.recompute(property_id, host_id)

    def recompute(self, property_id: str, host_id: str) -> None:
        document = compute_features(
            property_id, host_id, self.store.reservations_of_host(host_id), self.store.reviews_of_property(property_id),
            self.clock(),
        )
        self.store.write_features(document)
