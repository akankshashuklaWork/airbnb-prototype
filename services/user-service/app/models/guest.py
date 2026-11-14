"""Request/response models for guests and login (docs/api-specification.md 2). Unknown fields are rejected (REQ-SEC-03)."""
from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from api_contract import StrictModel
from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+\-() ]{7,20}$")

# Passwords are NOT trimmed: leading/trailing spaces are part of the secret.
Password = Annotated[str, StringConstraints(strip_whitespace=False, min_length=8, max_length=72)]  # bcrypt reads 72 bytes
LoginPassword = Annotated[str, StringConstraints(strip_whitespace=False, min_length=1, max_length=72)]


def normalise_email(value: str) -> str:
    """Emails are stored lower-case so 'A@x.com' and 'a@x.com' cannot both register."""
    value = value.strip().lower()
    if len(value) > 255 or not EMAIL_RE.match(value):
        raise ValueError("must be a valid email address (at most 255 characters)")
    return value


def _check_phone(value: str | None) -> str | None:
    if value is not None and not PHONE_RE.match(value):
        raise ValueError("must be 7-20 characters of digits and + - ( )")
    return value


class GuestCreate(StrictModel):
    first_name: str = Field(min_length=1, max_length=80)
    last_name: str = Field(min_length=1, max_length=80)
    email: str
    password: Password
    phone: str | None = None
    location: str | None = Field(default=None, max_length=120)
    profile_photo_url: str | None = Field(default=None, max_length=500)
    preferences: dict[str, Any] | None = None

    _email = field_validator("email")(normalise_email)
    _phone = field_validator("phone")(_check_phone)


class GuestRef(StrictModel):
    guest_id: str = Field(min_length=3, max_length=64)


class GuestUpdate(StrictModel):
    """Only these fields may change. Email, counters and ids are not updatable (extra fields are rejected)."""

    guest_id: str = Field(min_length=3, max_length=64)
    first_name: str | None = Field(default=None, min_length=1, max_length=80)
    last_name: str | None = Field(default=None, min_length=1, max_length=80)
    phone: str | None = None
    location: str | None = Field(default=None, max_length=120)
    profile_photo_url: str | None = Field(default=None, max_length=500)
    preferences: dict[str, Any] | None = None

    _phone = field_validator("phone")(_check_phone)

    @model_validator(mode="after")
    def _check_changes(self) -> GuestUpdate:
        sent = self.changes()
        if not sent:
            raise ValueError("provide at least one field to update")
        for name in ("first_name", "last_name"):
            if name in sent and sent[name] is None:
                raise ValueError(f"{name} cannot be cleared")
        return self

    def changes(self) -> dict[str, Any]:
        """Fields the client actually sent; an explicit null clears an optional field."""
        return {k: getattr(self, k) for k in self.model_fields_set if k != "guest_id"}


class GuestSearch(StrictModel):
    q: str | None = Field(default=None, min_length=1, max_length=80)  # name or email prefix
    location: str | None = Field(default=None, min_length=1, max_length=120)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=50)


class LoginRequest(StrictModel):
    email: str
    password: LoginPassword
    role: Literal["guest", "host"]

    _email = field_validator("email")(normalise_email)


class Guest(BaseModel):
    """A guest as stored and returned. The password hash lives only in `credentials`, never here."""

    guest_id: str
    first_name: str
    last_name: str
    email: str
    phone: str | None = None
    location: str | None = None
    profile_photo_url: str | None = None
    preferences: dict[str, Any] | None = None
    saved_properties_count: int = 0  # system-maintained by the user-worker (REQ-USR-03)
    booking_count: int = 0  # system-maintained by the user-worker (REQ-USR-03)
    profile_created_datetime: datetime

    def to_response(self) -> dict[str, Any]:
        data = self.model_dump(mode="python")
        data["profile_created_datetime"] = iso_utc(self.profile_created_datetime)
        return data

    def to_public(self) -> dict[str, Any]:
        """What a host may see about a guest."""
        return {
            "guest_id": self.guest_id,
            "first_name": self.first_name,
            "last_name": self.last_name,
            "location": self.location,
            "profile_photo_url": self.profile_photo_url,
        }


def iso_utc(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
