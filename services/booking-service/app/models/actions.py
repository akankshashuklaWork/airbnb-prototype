"""Request models for the host actions (docs/api-specification.md 4). Unknown fields are rejected."""

from __future__ import annotations

from api_contract import StrictModel
from pydantic import Field


class ApproveRequest(StrictModel):
    reservation_id: str = Field(min_length=3, max_length=64)
    expected_row_version: int | None = Field(
        default=None, ge=1
    )  # optimistic check: refuse if the row changed since I read it


class DeclineRequest(StrictModel):
    reservation_id: str = Field(min_length=3, max_length=64)
    reason: str | None = Field(default=None, min_length=1, max_length=500)


class CancelRequest(StrictModel):
    reservation_id: str = Field(min_length=3, max_length=64)
    reason: str | None = Field(default=None, max_length=500)  # required when the host cancels (checked in the domain)
