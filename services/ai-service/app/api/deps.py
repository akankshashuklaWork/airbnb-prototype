"""Route dependencies: the signed-in guest, the Idempotency-Key header and the services on app.state."""
from __future__ import annotations

import re
from typing import Annotated

from api_contract import ApiError, ErrorCode
from fastapi import Header, Request

from ..domain.requests import RequestService
from ..domain.security import Caller, decode_token
from ..store.tasks import TaskStore

_KEY = re.compile(r"^[A-Za-z0-9_\-:.]{8,128}$")


def get_guest(request: Request) -> Caller:
    header = request.headers.get("authorization")
    if header is None:
        raise ApiError.unauthenticated()
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ApiError.unauthenticated("Malformed Authorization header")
    caller = decode_token(request.app.state.settings, token.strip())
    if caller.role != "guest":
        raise ApiError.forbidden("Only guests can use the AI assistant")
    return caller


def idempotency_key(key: Annotated[str | None, Header(alias="Idempotency-Key")] = None) -> str:
    if key is None or not _KEY.fullmatch(key):
        message = "Idempotency-Key header is required (8 to 128 safe characters)"
        raise ApiError.unprocessable(ErrorCode.VALIDATION_ERROR, message)
    return key


def get_requests(request: Request) -> RequestService:
    return request.app.state.requests


def get_tasks(request: Request) -> TaskStore:
    return request.app.state.tasks


def owned_task(tasks: TaskStore, task_id: str, guest_sub: str) -> dict:
    """The task if it exists and belongs to this guest, else the 503 / 404 / 403 the spec names."""
    try:
        task = tasks.get(task_id)
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Task store unavailable") from exc
    if task is None:
        raise ApiError.not_found(ErrorCode.TASK_NOT_FOUND, "Unknown task")
    if task["guest_id"] != guest_sub:
        raise ApiError.forbidden("This task belongs to another guest", ErrorCode.NOT_OWNER)
    return task
