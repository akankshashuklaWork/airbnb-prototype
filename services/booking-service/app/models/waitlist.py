from __future__ import annotations

from datetime import date
from typing import Annotated

from api_contract import StrictModel
from pydantic import Field, StringConstraints, model_validator

PropertyId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=64)]
WaitlistId = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=48)]


class WaitlistJoinRequest(StrictModel):
    property_id: PropertyId
    check_in: date
    check_out: date
    guest_count: Annotated[int, Field(ge=1, le=16)]

    @model_validator(mode="after")
    def check_stay(self):
        nights = (self.check_out - self.check_in).days
        if self.check_in < date.today():
            raise ValueError("check_in cannot be in the past")
        if not 1 <= nights <= 30:
            raise ValueError("A waitlist stay must be between 1 and 30 nights")
        return self


class WaitlistEntryRequest(StrictModel):
    waitlist_id: WaitlistId


class WaitlistPageRequest(StrictModel):
    page: Annotated[int, Field(ge=1)] = 1
    page_size: Annotated[int, Field(ge=1, le=100)] = 20
