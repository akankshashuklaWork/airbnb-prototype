"""Requests for saving listings (docs/api-specification.md 3: /properties/save, /properties/saved; US-06)."""
from __future__ import annotations

from typing import Literal

from api_contract import StrictModel
from pydantic import Field


class SaveRequest(StrictModel):
    property_id: str = Field(min_length=3, max_length=64)
    action: Literal["save", "unsave"] = "save"


class SavedListRequest(StrictModel):
    page: int = Field(default=1, ge=1, le=1000)
    page_size: int = Field(default=20, ge=1, le=50)
