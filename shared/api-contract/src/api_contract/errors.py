"""One error vocabulary for every REST service (docs/api-specification.md §1.1)."""
from __future__ import annotations

from typing import Any


class ErrorCode:
    # 400 / 401 / 403
    MALFORMED_JSON = "MALFORMED_JSON"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    TOKEN_EXPIRED = "TOKEN_EXPIRED"
    FORBIDDEN = "FORBIDDEN"
    NOT_OWNER = "NOT_OWNER"
    NOT_A_PARTICIPANT = "NOT_A_PARTICIPANT"
    # 404
    NOT_FOUND = "NOT_FOUND"  # unknown route
    GUEST_NOT_FOUND = "GUEST_NOT_FOUND"
    HOST_NOT_FOUND = "HOST_NOT_FOUND"
    PROPERTY_NOT_FOUND = "PROPERTY_NOT_FOUND"
    RESERVATION_NOT_FOUND = "RESERVATION_NOT_FOUND"
    THREAD_NOT_FOUND = "THREAD_NOT_FOUND"
    REVIEW_NOT_FOUND = "REVIEW_NOT_FOUND"
    TASK_NOT_FOUND = "TASK_NOT_FOUND"
    WAITLIST_NOT_FOUND = "WAITLIST_NOT_FOUND"
    # 405
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    # 409
    DUPLICATE_EMAIL = "DUPLICATE_EMAIL"
    DATES_UNAVAILABLE = "DATES_UNAVAILABLE"
    STALE_VERSION = "STALE_VERSION"
    STALE_AVAILABILITY = "STALE_AVAILABILITY"
    INVALID_STATE_TRANSITION = "INVALID_STATE_TRANSITION"
    ALREADY_REVIEWED = "ALREADY_REVIEWED"
    ALREADY_RESPONDED = "ALREADY_RESPONDED"
    ALREADY_ON_WAITLIST = "ALREADY_ON_WAITLIST"
    IDEMPOTENCY_KEY_REUSED = "IDEMPOTENCY_KEY_REUSED"
    RESULT_NOT_READY = "RESULT_NOT_READY"
    # 422
    VALIDATION_ERROR = "VALIDATION_ERROR"
    CANCELLATION_WINDOW_CLOSED = "CANCELLATION_WINDOW_CLOSED"
    STAY_NOT_COMPLETED = "STAY_NOT_COMPLETED"
    REASON_REQUIRED = "REASON_REQUIRED"
    ENVELOPE_INVALID = "ENVELOPE_INVALID"
    # 5xx
    INTERNAL_ERROR = "INTERNAL_ERROR"
    EVENT_BUS_UNAVAILABLE = "EVENT_BUS_UNAVAILABLE"
    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    DEPENDENCY_UNAVAILABLE = "DEPENDENCY_UNAVAILABLE"
    DEPENDENCY_TIMEOUT = "DEPENDENCY_TIMEOUT"
    HTTP_ERROR = "HTTP_ERROR"


class ApiError(Exception):
    """Raise this from any route; the app turns it into the standard error body with the right HTTP status."""

    def __init__(self, status_code: int, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(f"{status_code} {code}: {message}")
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}

    # Convenience constructors (one per status class in the spec)
    @classmethod
    def unauthenticated(cls, message: str = "Authentication required", code: str = ErrorCode.UNAUTHENTICATED) -> ApiError:
        return cls(401, code, message)

    @classmethod
    def forbidden(cls, message: str = "Not allowed", code: str = ErrorCode.FORBIDDEN) -> ApiError:
        return cls(403, code, message)

    @classmethod
    def not_found(cls, code: str, message: str, details: dict[str, Any] | None = None) -> ApiError:
        return cls(404, code, message, details)

    @classmethod
    def conflict(cls, code: str, message: str, details: dict[str, Any] | None = None) -> ApiError:
        return cls(409, code, message, details)

    @classmethod
    def unprocessable(cls, code: str, message: str, details: dict[str, Any] | None = None) -> ApiError:
        return cls(422, code, message, details)

    @classmethod
    def unavailable(cls, code: str, message: str) -> ApiError:
        return cls(503, code, message)
