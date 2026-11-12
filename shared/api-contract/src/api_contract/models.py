"""Common request/response helpers.

Every request body model should extend StrictModel: unknown fields are rejected (REQ-SEC-03) and strings are trimmed.
Every success response is `{"data": ..., "trace_id": ...}`; lists add a `page` block (docs/api-specification.md §1).
"""
from __future__ import annotations

from typing import Any

from fastapi import Request
from pydantic import BaseModel, ConfigDict

from .trace import get_trace_id


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def ok(request: Request, data: Any) -> dict[str, Any]:
    return {"data": data, "trace_id": get_trace_id(request)}


def paged(request: Request, items: list[Any], *, page: int, page_size: int, total: int) -> dict[str, Any]:
    return {
        "data": items,
        "page": {"page": page, "page_size": page_size, "total": total},
        "trace_id": get_trace_id(request),
    }
