"""Request/response models for listings (docs/api-specification.md 1.2 and 3). Unknown fields are rejected."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Literal

from api_contract import StrictModel
from pydantic import BaseModel, Field, field_validator, model_validator

# Same vocabulary as property_db: the ENUM on properties.property_type and the rows seeded into `amenities`.
PropertyType = Literal["APARTMENT", "HOUSE", "CONDO", "ROOM", "CABIN", "LOFT", "VILLA"]
Amenity = Literal[
    "wifi", "kitchen", "parking", "pool", "air_conditioning", "heating", "washer", "dryer",
    "workspace", "gym", "ev_charger", "tv", "hot_tub", "bbq", "balcony", "fireplace",
]
EditableStatus = Literal["DRAFT", "ACTIVE", "INACTIVE"]  # DELETED is reached only through /properties/delete
CLEARABLE_FIELDS = frozenset({"postal_code", "latitude", "longitude"})  # optional columns an explicit null may clear


class Image(StrictModel):
    url: str = Field(min_length=1, max_length=500)
    alt_text: str = Field(min_length=1, max_length=200)


def _check_bathrooms(value: Decimal | None) -> Decimal | None:
    if value is not None and (value * 2) % 1 != 0:
        raise ValueError("bathrooms must be a multiple of 0.5")
    return value


def _dedupe(values: list[str] | None) -> list[str] | None:
    return None if values is None else sorted(set(values))


def _tidy_city(value: str | None) -> str | None:
    if value is None:
        return None
    value = " ".join(value.split())
    if not value:
        raise ValueError("city must not be blank")
    return value.title() if value.isupper() or value.islower() else value


class PropertyCreate(StrictModel):
    """Every field a host may set. Ranges come from the spec's common validation table (1.2)."""

    title: str = Field(min_length=1, max_length=160)
    description: str = Field(min_length=1, max_length=5000)
    property_type: PropertyType
    address_line: str = Field(min_length=1, max_length=200)
    city: str = Field(min_length=1, max_length=80)
    state: str = Field(min_length=1, max_length=40)
    country: str = Field(default="US", min_length=2, max_length=2)
    postal_code: str | None = Field(default=None, max_length=16)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    capacity: int = Field(ge=1, le=16)
    bedrooms: int = Field(ge=0, le=20)
    bathrooms: Decimal = Field(ge=0, le=20)
    nightly_price: Decimal = Field(ge=1, le=10000, decimal_places=2)
    cleaning_fee: Decimal = Field(default=Decimal("0"), ge=0, le=2000, decimal_places=2)
    amenities: list[Amenity] = Field(default_factory=list, max_length=16)
    instant_book: bool = False
    images: list[Image] = Field(default_factory=list, max_length=20)
    status: EditableStatus = "ACTIVE"

    _bath = field_validator("bathrooms")(_check_bathrooms)
    _amen = field_validator("amenities")(_dedupe)
    _city = field_validator("city")(_tidy_city)

    @field_validator("title", "description", "address_line", "city", "state", mode="before")
    @classmethod
    def _trim(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value


class PropertyRef(StrictModel):
    property_id: str = Field(min_length=3, max_length=64)


class PropertyUpdate(StrictModel):
    """Same fields as create, all optional; only the ones sent are changed. host_id can never change."""

    property_id: str = Field(min_length=3, max_length=64)
    expected_row_version: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, min_length=1, max_length=5000)
    property_type: PropertyType | None = None
    address_line: str | None = Field(default=None, min_length=1, max_length=200)
    city: str | None = Field(default=None, min_length=1, max_length=80)
    state: str | None = Field(default=None, min_length=1, max_length=40)
    country: str | None = Field(default=None, min_length=2, max_length=2)
    postal_code: str | None = Field(default=None, max_length=16)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    capacity: int | None = Field(default=None, ge=1, le=16)
    bedrooms: int | None = Field(default=None, ge=0, le=20)
    bathrooms: Decimal | None = Field(default=None, ge=0, le=20)
    nightly_price: Decimal | None = Field(default=None, ge=1, le=10000, decimal_places=2)
    cleaning_fee: Decimal | None = Field(default=None, ge=0, le=2000, decimal_places=2)
    amenities: list[Amenity] | None = Field(default=None, max_length=16)
    instant_book: bool | None = None
    images: list[Image] | None = Field(default=None, max_length=20)
    status: EditableStatus | None = None

    _bath = field_validator("bathrooms")(_check_bathrooms)
    _amen = field_validator("amenities")(_dedupe)
    _city = field_validator("city")(_tidy_city)

    @model_validator(mode="after")
    def _check_changes(self) -> PropertyUpdate:
        sent = self.changes()
        if not sent:
            raise ValueError("provide at least one field to update")
        cleared = [k for k, v in sent.items() if v is None and k not in CLEARABLE_FIELDS]
        if cleared:
            raise ValueError(f"these fields cannot be cleared: {', '.join(sorted(cleared))}")
        return self

    def changes(self) -> dict[str, Any]:
        skip = {"property_id", "expected_row_version"}
        out = {k: getattr(self, k) for k in self.model_fields_set if k not in skip}
        if "images" in out and out["images"] is not None:
            out["images"] = [img.model_dump() for img in out["images"]]
        return out


class Property(BaseModel):
    """A listing as stored."""

    property_id: str
    host_id: str
    title: str
    description: str
    property_type: str
    address_line: str
    city: str
    state: str
    country: str = "US"
    postal_code: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    capacity: int
    bedrooms: int
    bathrooms: Decimal
    nightly_price: Decimal
    cleaning_fee: Decimal = Decimal("0")
    amenities: list[str] = Field(default_factory=list)
    instant_book: bool = False
    images: list[dict[str, str]] = Field(default_factory=list)
    status: str = "ACTIVE"
    rating: Decimal = Decimal("0")
    review_count: int = 0
    row_version: int = 1
    availability_version: int = 0
    created_datetime: datetime

    def to_response(self) -> dict[str, Any]:
        data = self.model_dump(mode="json")
        for key in ("nightly_price", "cleaning_fee", "bathrooms", "rating", "latitude", "longitude"):
            if data[key] is not None:
                data[key] = float(data[key])  # spec: money is a JSON number, not a string
        data["created_datetime"] = self.created_datetime.strftime("%Y-%m-%dT%H:%M:%SZ")
        return data
