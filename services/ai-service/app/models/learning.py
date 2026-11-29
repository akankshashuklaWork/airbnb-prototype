from __future__ import annotations

from typing import Annotated, Literal

from api_contract import StrictModel
from pydantic import StringConstraints

FeedbackNote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class FeedbackRequest(StrictModel):
    label: Literal["HELPFUL", "INCORRECT"]
    note: FeedbackNote | None = None
