"""Trace-id handling for REST entry points (docs/kafka-event-contracts.md §7)."""
from __future__ import annotations

import re

from event_contracts import new_trace_id
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

TRACE_HEADER = "X-Trace-Id"
_TRACE_RE = re.compile(r"^trace-[A-Za-z0-9-]{8,64}$")


def get_trace_id(request: Request) -> str:
    """The trace_id of this request (set by TraceMiddleware). Copy it into every event you publish."""
    trace_id = getattr(request.state, "trace_id", None)
    return trace_id or new_trace_id()


class TraceMiddleware(BaseHTTPMiddleware):
    """Accept a valid incoming X-Trace-Id, otherwise create one; always echo it back on the response."""

    async def dispatch(self, request, call_next):
        incoming = request.headers.get(TRACE_HEADER)
        request.state.trace_id = incoming if incoming and _TRACE_RE.match(incoming) else new_trace_id()
        response = await call_next(request)
        response.headers[TRACE_HEADER] = request.state.trace_id
        return response
