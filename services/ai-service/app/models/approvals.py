"""Request models for POST /ai/tasks/{id}/approve and /reject (docs/api-specification.md 8). Unknown fields are rejected."""
from __future__ import annotations

from typing import Annotated, Literal

from api_contract import StrictModel
from pydantic import StringConstraints

EditedText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
ReasonCategory = Literal["WRONG_PROPERTY", "MISSED_CONSTRAINT", "SAFETY_CONCERN", "BAD_EXPLANATION", "OTHER"]


class ApproveRequest(StrictModel):
    edited_text: EditedText | None = None  # present = the guest edited the recommendation (decision EDITED)
    note: Note | None = None  # the guest's reason for the edit


class RejectRequest(StrictModel):
    reason_category: ReasonCategory
    reason: Note | None = None
