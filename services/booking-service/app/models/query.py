"""Request models for the booking read endpoints (docs/api-specification.md 4, REQ-BOOK-01). Unknown fields are rejected."""

from __future__ import annotations

from datetime import date
from typing import Literal

from api_contract import StrictModel
from pydantic import Field, model_validator

Status = Literal["PENDING", "CONFIRMED", "DECLINED", "REJECTED", "CANCELLED", "EXPIRED"]


class BookingRef(StrictModel):
    reservation_id: str = Field(min_length=3, max_length=64)


class _Paged(StrictModel):
    page: int = Field(default=1, ge=1, le=10_000)
    page_size: int = Field(default=20, ge=1, le=50)


class ByPropertyRequest(_Paged):
    property_id: str = Field(min_length=3, max_length=64)
    status: list[Status] | None = Field(default=None, max_length=6)
    from_: date | None = Field(default=None, alias="from")  # stays that overlap [from, to)
    to: date | None = None

    @model_validator(mode="after")
    def _range(self) -> ByPropertyRequest:
        if self.from_ and self.to and self.to <= self.from_:
            raise ValueError("to must be after from")
        return self


class ByHostRequest(_Paged):
    host_id: str = Field(min_length=3, max_length=64)
    status: list[Status] | None = Field(default=None, max_length=6)


class ByGuestRequest(_Paged):
    guest_id: str = Field(min_length=3, max_length=64)
    status: list[Status] | None = Field(default=None, max_length=6)
    upcoming: bool | None = None  # true: the stay has not finished yet; false: it has
