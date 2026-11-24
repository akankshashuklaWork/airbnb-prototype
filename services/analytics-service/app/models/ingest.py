"""Request model for POST /events/ingest, client mode (docs/api-specification.md 7). Unknown fields are rejected."""
from __future__ import annotations

from typing import Annotated, Any

from api_contract import StrictModel
from pydantic import Field, StringConstraints

SessionId = Annotated[str, StringConstraints(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_\-]+$")]


class IngestRequest(StrictModel):
    """A visitor's event: the service builds the envelope itself. (Envelope mode arrives in the next PR.)"""

    event_type: str = Field(max_length=100)
    payload: dict[str, Any]
    session_id: SessionId
