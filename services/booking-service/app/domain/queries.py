"""Who may read which reservation, and how lists are filtered (US-20 part A; REQ-BOOK-01).

* get        - the guest who made it, or the host who owns the property.
* byGuest    - only the guest themselves.
* byProperty - only the owner of that property. The booking database knows a host only through reservations, so the
               owner of a property with no reservations yet is asked from property-service (the source of truth).
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

from api_contract import ApiError, ErrorCode
from platform_kit import PermanentError, TransientError

from ..models.query import ByGuestRequest, ByPropertyRequest
from ..repository.reads import ReservationReader, format_history, format_reservation
from .security import Claims
from .worker import PropertyDirectory


class ReservationQueries:
    def __init__(
        self, repo: ReservationReader, directory: PropertyDirectory, today: Callable[[], date] = date.today
    ) -> None:
        self._repo = repo
        self._directory = directory
        self._today = today

    def get(self, claims: Claims, reservation_id: str) -> dict[str, Any]:
        row = self._repo.get_reservation(reservation_id)
        if row is None:
            raise ApiError.not_found(
                ErrorCode.RESERVATION_NOT_FOUND, "No such reservation (it may still be processing; try again shortly)"
            )
        mine = (claims.role == "guest" and claims.sub == row["guest_id"]) or (
            claims.role == "host" and claims.sub == row["host_id"]
        )
        if not mine:
            raise ApiError.forbidden("This reservation is not yours", ErrorCode.NOT_OWNER)
        return {**format_reservation(row), "history": [format_history(h) for h in self._repo.get_history(reservation_id)]}

    def by_guest(self, claims: Claims, req: ByGuestRequest) -> tuple[list[dict[str, Any]], int]:
        if claims.role != "guest" or claims.sub != req.guest_id:
            raise ApiError.forbidden("You can only list your own reservations", ErrorCode.NOT_OWNER)
        today = self._today()
        rows, total = self._repo.list_by_guest(
            req.guest_id, req.status, req.upcoming, today, req.page_size, (req.page - 1) * req.page_size
        )
        return [self._summary(r, today) for r in rows], total

    def by_property(self, claims: Claims, req: ByPropertyRequest) -> tuple[list[dict[str, Any]], int]:
        if claims.role != "host":
            raise ApiError.forbidden("Only hosts can list a property's reservations", ErrorCode.FORBIDDEN)
        try:
            prop = self._directory.get_property(req.property_id)
        except (TransientError, PermanentError) as exc:
            raise ApiError.unavailable(
                ErrorCode.DEPENDENCY_UNAVAILABLE, "Property service unavailable; nothing changed, retry"
            ) from exc
        if prop is None:
            raise ApiError.not_found(ErrorCode.PROPERTY_NOT_FOUND, "No such property")
        if prop.host_id != claims.sub:
            raise ApiError.forbidden("This property is not yours", ErrorCode.NOT_OWNER)
        rows, total = self._repo.list_by_property(
            req.property_id, req.status, req.from_, req.to, req.page_size, (req.page - 1) * req.page_size
        )
        return [self._summary(r, self._today()) for r in rows], total

    @staticmethod
    def _summary(row: dict[str, Any], today: date) -> dict[str, Any]:
        item = format_reservation(row)
        # a finished, confirmed stay invites a review (whether one exists already is checked once reviews exist: US-05)
        item["review_prompt"] = item["status"] == "CONFIRMED" and row["check_out"] <= today
        return item
