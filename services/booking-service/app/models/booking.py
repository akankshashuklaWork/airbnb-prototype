"""POST /bookings/request request model (docs/api-specification.md 4, REQ-BOOK-01, US-19)."""
from __future__ import annotations

from datetime import date

from api_contract import StrictModel
from pydantic import Field, model_validator

MAX_NIGHTS = 30  # same stay rule the availability ledger enforces for RESERVE


class BookingRequest(StrictModel):
    property_id: str = Field(min_length=3, max_length=64)
    check_in: date
    check_out: date  # exclusive: the guest leaves this morning, so the last night is check_out - 1
    guest_count: int = Field(ge=1, le=16)
    guest_message: str | None = Field(default=None, max_length=1000)
    ai_task_id: str | None = Field(default=None, min_length=3, max_length=64)

    @model_validator(mode="after")
    def _check_dates(self) -> BookingRequest:
        nights = (self.check_out - self.check_in).days
        if not 1 <= nights <= MAX_NIGHTS:
            raise ValueError(f"a stay is 1 to {MAX_NIGHTS} nights (check_out must be after check_in)")
        if self.check_in < date.today():
            raise ValueError("check_in cannot be in the past")
        return self
