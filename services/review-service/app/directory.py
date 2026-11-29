"""Authoritative booking and property lookups with caller credentials and bounded waits."""

from datetime import date
from typing import Literal

import httpx
from api_contract import ApiError, ErrorCode
from pydantic import BaseModel, field_validator

from .models import Identifier


class Reservation(BaseModel):
    reservation_id: Identifier
    property_id: Identifier
    guest_id: Identifier
    host_id: Identifier
    check_out: date
    status: Literal["PENDING", "CONFIRMED", "DECLINED", "CANCELLED", "REJECTED", "EXPIRED"]

    @field_validator("check_out", mode="before")
    @classmethod
    def calendar_date(cls, value):
        if not isinstance(value, str) or len(value) != 10:
            raise ValueError("Expected an ISO calendar date")
        return date.fromisoformat(value)


class Property(BaseModel):
    property_id: Identifier
    host_id: Identifier


class Directory:
    def __init__(self, settings):
        self.settings = settings

    def get(self, base, path, body, token, trace_id):
        headers = {"X-Trace-Id": trace_id}
        if token:
            headers["Authorization"] = token
        try:
            response = httpx.post(base + path, json=body, timeout=3, headers=headers)
        except httpx.TimeoutException as exc:
            raise ApiError(504, ErrorCode.DEPENDENCY_TIMEOUT, "Stay or property lookup timed out") from exc
        except httpx.HTTPError as exc:
            raise self.unavailable() from exc
        if response.status_code == 404:
            code = ErrorCode.RESERVATION_NOT_FOUND if path == "/bookings/get" else ErrorCode.PROPERTY_NOT_FOUND
            raise ApiError.not_found(code, "Stay or property not found")
        if response.status_code == 401:
            raise ApiError.unauthenticated("Stay or property lookup requires valid authentication")
        if response.status_code == 403:
            raise ApiError.forbidden("This stay or property belongs to another account", ErrorCode.NOT_OWNER)
        try:
            response.raise_for_status()
            envelope = response.json()
            if not isinstance(envelope, dict) or not isinstance(envelope.get("data"), dict):
                raise ValueError("Invalid response envelope")
            return envelope["data"]
        except (httpx.HTTPError, ValueError) as exc:
            raise self.unavailable() from exc

    @staticmethod
    def unavailable():
        return ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Stay or property lookup unavailable")

    def reservation(self, reservation_id, token, trace_id):
        result = self.get(self.settings.booking_url, "/bookings/get", {"reservation_id": reservation_id}, token, trace_id)
        try:
            stay = Reservation.model_validate(result)
            if (
                stay.reservation_id != reservation_id
                or not stay.guest_id.startswith("guest-")
                or not stay.host_id.startswith("host-")
            ):
                raise ValueError("Reservation identity mismatch")
            return stay.model_dump()
        except ValueError as exc:
            raise self.unavailable() from exc

    def property(self, property_id, token, trace_id):
        result = self.get(self.settings.property_url, "/properties/get", {"property_id": property_id}, token, trace_id)
        try:
            listing = Property.model_validate(result)
            if listing.property_id != property_id or not listing.host_id.startswith("host-"):
                raise ValueError("Property identity mismatch")
            return listing.model_dump()
        except ValueError as exc:
            raise self.unavailable() from exc
