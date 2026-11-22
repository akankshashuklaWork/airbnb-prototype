"""Request/response models for hosts (docs/api-specification.md 2). Unknown fields are rejected (REQ-SEC-03)."""
from __future__ import annotations

from datetime import date
from typing import Any

from api_contract import StrictModel
from pydantic import BaseModel, Field, field_validator, model_validator

from .guest import Password, _check_phone, normalise_email

VERIFICATION_STATUSES = ("UNVERIFIED", "PENDING", "VERIFIED")
ACCESS_LEVELS = ("BASIC", "VERIFIED", "ADMIN")


class HostCreate(StrictModel):
    name: str = Field(min_length=1, max_length=160)
    email: str
    password: Password
    phone: str | None = None
    profile_photo_url: str | None = Field(default=None, max_length=500)

    _email = field_validator("email")(normalise_email)
    _phone = field_validator("phone")(_check_phone)


class HostRef(StrictModel):
    host_id: str = Field(min_length=3, max_length=64)


class HostUpdate(StrictModel):
    """Only name, phone and photo may change. Email, verification, rates and access level are not updatable."""

    host_id: str = Field(min_length=3, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=160)
    phone: str | None = None
    profile_photo_url: str | None = Field(default=None, max_length=500)

    _phone = field_validator("phone")(_check_phone)

    @model_validator(mode="after")
    def _check_changes(self) -> HostUpdate:
        sent = self.changes()
        if not sent:
            raise ValueError("provide at least one field to update")
        if "name" in sent and sent["name"] is None:
            raise ValueError("name cannot be cleared")
        return self

    def changes(self) -> dict[str, Any]:
        """Fields the client actually sent; an explicit null clears an optional field."""
        return {k: getattr(self, k) for k in self.model_fields_set if k != "host_id"}


class Host(BaseModel):
    """A host as stored. The password hash lives only in `credentials`."""

    host_id: str
    name: str
    email: str
    phone: str | None = None
    profile_photo_url: str | None = None
    verification_status: str = "UNVERIFIED"
    response_rate: float = 0.0  # system-maintained from booking decisions (REQ-USR-03)
    response_time: int = 0  # system-maintained, minutes
    host_since: date
    access_level: str = "BASIC"

    def to_response(self) -> dict[str, Any]:
        """Everything: shown to the host themself."""
        data = self.model_dump(mode="python")
        data["host_since"] = self.host_since.isoformat()
        return data

    def to_public(self) -> dict[str, Any]:
        """What any other signed-in user sees: no email, phone or access level."""
        return {
            "host_id": self.host_id, "name": self.name, "profile_photo_url": self.profile_photo_url,
            "verification_status": self.verification_status, "response_rate": self.response_rate,
            "response_time": self.response_time, "host_since": self.host_since.isoformat(),
        }
