"""Request model for POST /ai/requests (docs/api-specification.md 8). Unknown fields are rejected."""
from __future__ import annotations

from typing import Annotated

from api_contract import StrictModel
from pydantic import Field, StringConstraints

RequestText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=1000)]
FaultSpec = Annotated[str, StringConstraints(min_length=1, max_length=100)]


class AIRequest(StrictModel):
    request_text: RequestText
    max_results: int | None = Field(default=None, ge=1, le=10)
    disable_auditor: bool | None = None  # benchmark only
    inject_fault: FaultSpec | None = None  # only accepted when AI_FAULT_INJECTION=1

    def options(self) -> dict[str, object]:
        return {k: v for k, v in self.model_dump(exclude={"request_text"}).items() if v is not None}
