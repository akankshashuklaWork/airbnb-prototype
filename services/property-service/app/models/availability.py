"""POST /properties/availability request model (docs/api-specification.md 3, REQ-PROP-03/04, US-13)."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Literal

from api_contract import StrictModel
from pydantic import Field, model_validator

Action = Literal["QUERY", "BLOCK", "UNBLOCK", "RESERVE", "RELEASE"]
MAX_LENGTH = {"QUERY": 366, "BLOCK": 365, "RESERVE": 30}  # nights; BLOCK = DB check chk_block_len, RESERVE = stay rule


class AvailabilityRequest(StrictModel):
    action: Action
    property_id: str = Field(min_length=3, max_length=64)
    start_date: date | None = None  # first night
    end_date: date | None = None  # day after the last night (exclusive), like check_out
    availability_id: str | None = Field(default=None, min_length=3, max_length=64)
    reservation_id: str | None = Field(default=None, min_length=3, max_length=64)
    expected_version: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _check(self) -> AvailabilityRequest:
        if self.action in MAX_LENGTH:
            if self.start_date is None or self.end_date is None:
                raise ValueError(f"{self.action} needs start_date and end_date")
            nights = (self.end_date - self.start_date).days
            if not 1 <= nights <= MAX_LENGTH[self.action]:
                raise ValueError(f"{self.action} covers 1 to {MAX_LENGTH[self.action]} nights (end_date is exclusive)")
            if self.action != "QUERY" and self.start_date < date.today():
                raise ValueError("start_date cannot be in the past")
        if self.action == "UNBLOCK" and not self.availability_id:
            raise ValueError("UNBLOCK needs availability_id")
        if self.action in ("RESERVE", "RELEASE") and not self.reservation_id:
            raise ValueError(f"{self.action} needs reservation_id")
        return self

    def nights(self) -> list[date]:
        assert self.start_date and self.end_date
        return [self.start_date + timedelta(days=i) for i in range((self.end_date - self.start_date).days)]
