"""Request model for POST /events/ingest (docs/api-specification.md 7). Unknown fields are rejected."""
from __future__ import annotations

from typing import Annotated, Any

from api_contract import StrictModel
from pydantic import Field, StringConstraints, model_validator

SessionId = Annotated[str, StringConstraints(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")]


class IngestRequest(StrictModel):
    """Exactly one mode: client mode (event_type + payload + session_id) or envelope mode (envelope)."""

    event_type: str | None = Field(default=None, max_length=100)
    payload: dict[str, Any] | None = None
    session_id: SessionId | None = None
    envelope: dict[str, Any] | None = None

    @model_validator(mode="after")
    def _one_mode(self) -> IngestRequest:
        client = (self.event_type, self.payload, self.session_id)
        if self.envelope is not None:
            if any(v is not None for v in client):
                raise ValueError("send either an envelope or event_type + payload + session_id, not both")
        elif any(v is None for v in client):
            raise ValueError("client mode needs event_type, payload and session_id")
        return self
