"""Search request model (docs/api-specification.md 3, REQ-GW-02, REQ-PROP-02). Unknown fields are rejected."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

from api_contract import StrictModel
from pydantic import Field, model_validator

from .property import Amenity, PropertyType

Sort = Literal["rating_desc", "price_asc", "price_desc"]
MAX_NIGHTS = 30


class FacetsRequest(StrictModel):
    city: str | None = Field(default=None, min_length=1, max_length=80)  # what the guest has typed so far (a prefix)


class SearchRequest(StrictModel):
    city: str | None = Field(default=None, min_length=1, max_length=80)
    check_in: date | None = None
    check_out: date | None = None
    min_price: Decimal | None = Field(default=None, ge=0, le=10000)
    max_price: Decimal | None = Field(default=None, ge=0, le=10000)
    property_type: PropertyType | None = None
    guests: int | None = Field(default=None, ge=1, le=16)
    amenities: list[Amenity] = Field(default_factory=list, max_length=16)
    min_rating: Decimal | None = Field(default=None, ge=0, le=5)
    host_id: str | None = Field(default=None, min_length=3, max_length=64)
    sort: Sort = "rating_desc"
    page: int = Field(default=1, ge=1, le=1000)
    page_size: int = Field(default=20, ge=1, le=50)

    @model_validator(mode="after")
    def _check(self) -> SearchRequest:
        if (self.check_in is None) != (self.check_out is None):
            raise ValueError("send both check_in and check_out, or neither")
        if self.check_in is not None and self.check_out is not None:
            nights = (self.check_out - self.check_in).days
            if not 1 <= nights <= MAX_NIGHTS:
                raise ValueError(f"check_out must be 1 to {MAX_NIGHTS} nights after check_in")
            if self.check_in < date.today():
                raise ValueError("check_in cannot be in the past")
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise ValueError("min_price cannot be greater than max_price")
        return self


@dataclass(frozen=True)
class SearchCriteria:
    """What the repository filters on. Built by the domain, so `statuses` is never taken from the client."""

    city: str | None = None
    check_in: date | None = None
    check_out: date | None = None
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    property_type: str | None = None
    guests: int | None = None
    amenities: tuple[str, ...] = ()
    min_rating: Decimal | None = None
    host_id: str | None = None
    statuses: tuple[str, ...] = ("ACTIVE",)
    sort: str = "rating_desc"
    limit: int = 20
    offset: int = 0
