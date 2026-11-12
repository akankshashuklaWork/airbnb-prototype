"""create_app(): the one way every service builds its FastAPI app, so errors, trace ids and health checks are uniform."""
from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .errors import ApiError, ErrorCode
from .trace import TRACE_HEADER, TraceMiddleware, get_trace_id

log = logging.getLogger("api")

ReadinessCheck = Callable[[], Any]  # raises if the dependency is unreachable

_STATUS_TO_CODE = {
    401: ErrorCode.UNAUTHENTICATED,
    403: ErrorCode.FORBIDDEN,
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.METHOD_NOT_ALLOWED,
}


def error_response(
    request: Request, status: int, code: str, message: str, details: dict[str, Any] | None = None
) -> JSONResponse:
    trace_id = get_trace_id(request)
    body = {"error": {"code": code, "message": message, "details": details or {}, "trace_id": trace_id}}
    return JSONResponse(status_code=status, content=body, headers={TRACE_HEADER: trace_id})


async def _api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    return error_response(request, exc.status_code, exc.code, exc.message, exc.details)


async def _validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    if any(e.get("type") == "json_invalid" for e in errors):
        return error_response(request, 400, ErrorCode.MALFORMED_JSON, "Request body is not valid JSON")
    fields = [
        {
            "in": str(e["loc"][0]) if e.get("loc") else "body",
            "field": ".".join(str(p) for p in e.get("loc", ())[1:]),
            "message": e.get("msg", "invalid value"),
            "type": e.get("type", "value_error"),
        }
        for e in errors
    ]
    return error_response(request, 422, ErrorCode.VALIDATION_ERROR, "Request validation failed", {"fields": fields})


async def _http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = _STATUS_TO_CODE.get(exc.status_code, ErrorCode.HTTP_ERROR)
    return error_response(request, exc.status_code, code, str(exc.detail))


async def _unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
    log.exception("unhandled error trace_id=%s", get_trace_id(request))  # full detail goes to the log only
    return error_response(request, 500, ErrorCode.INTERNAL_ERROR, "Unexpected server error")


def create_app(
    service_name: str,
    *,
    version: str = "0.1.0",
    readiness_checks: dict[str, ReadinessCheck] | None = None,
    **fastapi_kwargs: Any,
) -> FastAPI:
    app = FastAPI(title=service_name, version=version, **fastapi_kwargs)
    app.add_middleware(TraceMiddleware)
    app.add_exception_handler(ApiError, _api_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_handler)
    app.add_exception_handler(StarletteHTTPException, _http_exception_handler)
    app.add_exception_handler(Exception, _unhandled_handler)

    checks = readiness_checks or {}

    @app.get("/health", tags=["ops"])
    def health() -> dict[str, str]:
        """Liveness: the process is up."""
        return {"status": "ok", "service": service_name}

    @app.get("/ready", tags=["ops"])
    def ready() -> JSONResponse:
        """Readiness: dependencies reachable? 503 if any check fails."""
        results: dict[str, str] = {}
        healthy = True
        for name, check in checks.items():
            try:
                check()
                results[name] = "ok"
            except Exception as exc:  # noqa: BLE001 - any failure means "not ready"
                results[name] = f"unavailable: {type(exc).__name__}"
                healthy = False
        return JSONResponse(
            status_code=200 if healthy else 503,
            content={"status": "ready" if healthy else "unavailable", "service": service_name, "checks": results},
        )

    return app
