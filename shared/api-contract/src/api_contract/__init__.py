"""Shared REST conventions: app factory, error model, trace ids, strict request models, route-conformance helpers."""
from .app import create_app, error_response
from .errors import ApiError, ErrorCode
from .models import StrictModel, ok, paged
from .trace import TRACE_HEADER, get_trace_id

__all__ = [
    "create_app", "error_response", "ApiError", "ErrorCode", "StrictModel", "ok", "paged", "TRACE_HEADER", "get_trace_id",
]
