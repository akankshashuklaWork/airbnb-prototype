from __future__ import annotations

from typing import Annotated, Literal

from api_contract import StrictModel
from pydantic import StringConstraints

EditedText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
ReasonCategory = Literal["WRONG_PROPERTY", "MISSED_CONSTRAINT", "SAFETY_CONCERN", "BAD_EXPLANATION", "OTHER"]


class ApproveRequest(StrictModel):
    edited_text: EditedText | None = None
    note: Note | None = None


class RejectRequest(StrictModel):
    reason_category: ReasonCategory
    reason: Note | None = None
