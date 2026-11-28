"""Validate cross-service references with the caller's existing authorization."""

import httpx
from api_contract import ApiError, ErrorCode


class Directory:
    def __init__(self, settings):
        self.settings = settings

    def get(self, base, path, body, token, trace_id):
        try:
            response = httpx.post(
                base + path, json=body, timeout=3, headers={"Authorization": token, "X-Trace-Id": trace_id}
            )
        except httpx.TimeoutException as exc:
            raise ApiError(504, ErrorCode.DEPENDENCY_TIMEOUT, "Account or stay lookup timed out") from exc
        except httpx.HTTPError as exc:
            raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Account or stay lookup unavailable") from exc
        if response.status_code == 404:
            codes = {
                "/guests/get": ErrorCode.GUEST_NOT_FOUND,
                "/hosts/get": ErrorCode.HOST_NOT_FOUND,
                "/properties/get": ErrorCode.PROPERTY_NOT_FOUND,
                "/bookings/get": ErrorCode.RESERVATION_NOT_FOUND,
            }
            raise ApiError.not_found(codes[path], "Account or stay not found")
        if response.status_code in (401, 403):
            raise ApiError.forbidden("This account or stay is not accessible")
        try:
            response.raise_for_status()
            envelope = response.json()
            if not isinstance(envelope, dict):
                raise ValueError("Invalid response envelope")
            result = envelope["data"]
            if not isinstance(result, dict):
                raise ValueError("Invalid response")
            return result
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Account or stay lookup unavailable") from exc

    def verify(self, caller, body, token, trace_id):
        other = "host" if caller.role == "guest" else "guest"
        profile = self.get(self.settings.user_url, f"/{other}s/get", {f"{other}_id": body.participant_id}, token, trace_id)
        if profile.get(f"{other}_id") != body.participant_id:
            raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Account lookup returned an invalid identity")
        host = caller.sub if caller.role == "host" else body.participant_id
        guest = caller.sub if caller.role == "guest" else body.participant_id
        property_id = body.property_id
        if body.reservation_id:
            stay = self.get(
                self.settings.booking_url, "/bookings/get", {"reservation_id": body.reservation_id}, token, trace_id
            )
            if stay.get("host_id") != host or stay.get("guest_id") != guest:
                raise ApiError.forbidden("Reservation participants do not match this conversation")
            if property_id and stay.get("property_id") != property_id:
                raise ApiError.unprocessable(ErrorCode.VALIDATION_ERROR, "Reservation and property do not match")
            property_id = stay.get("property_id")
            if not isinstance(property_id, str) or not property_id:
                raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Reservation property is unavailable")
        if property_id:
            listing = self.get(self.settings.property_url, "/properties/get", {"property_id": property_id}, token, trace_id)
            if listing.get("host_id") != host:
                raise ApiError.forbidden("This property belongs to another host")
        return property_id
