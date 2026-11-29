from __future__ import annotations

import secrets
import uuid
from datetime import UTC, datetime
from typing import Annotated

from api_contract import ApiError, ErrorCode, ok
from fastapi import APIRouter, Depends, Path, Request

from ..domain.security import Caller
from ..models.learning import FeedbackRequest
from ..store.learning import LearningStore, VersionConflict, VersionNotFound
from ..store.tasks import TaskStore
from .deps import get_guest, get_tasks, owned_task

router = APIRouter(tags=["ai"])
VersionId = Annotated[str, Path(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")]


def get_learning(request: Request) -> LearningStore:
    learning = getattr(request.app.state, "learning", None)
    if learning is None:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Learning store unavailable")
    return learning


def get_reviewer(request: Request) -> None:
    expected = request.app.state.settings.ai_reviewer_token
    if not expected:
        raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Reviewer authentication is not configured")
    provided = request.headers.get("X-Reviewer-Token", "")
    if not provided or not secrets.compare_digest(expected.encode("utf-8"), provided.encode("utf-8")):
        raise ApiError.forbidden("A valid reviewer token is required")


@router.post("/ai/tasks/{task_id}/feedback")
def submit_feedback(
    task_id: str,
    body: FeedbackRequest,
    request: Request,
    guest: Annotated[Caller, Depends(get_guest)],
    tasks: Annotated[TaskStore, Depends(get_tasks)],
    learning: Annotated[LearningStore, Depends(get_learning)],
):
    task = owned_task(tasks, task_id, guest.sub)
    try:
        finals = [message for message in tasks.messages(task_id) if message["event_type"] == "ai.results.final"]
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Message store unavailable") from exc
    recommendation = finals[-1]["payload"].get("recommended_property_id") if finals else None
    if recommendation is None:
        raise ApiError.conflict(ErrorCode.RESULT_NOT_READY, "There is no recommendation to review")
    feedback = {
        "feedback_id": f"feedback-{uuid.uuid4()}",
        "task_id": task_id,
        "trace_id": task["trace_id"],
        "guest_id": guest.sub,
        "recommendation": recommendation,
        "decision": body.label,
        "reason": body.note,
        "created_datetime": datetime.now(UTC),
    }
    try:
        learning.save_feedback(feedback)
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Feedback store unavailable") from exc
    return ok(request, {"feedback_id": feedback["feedback_id"], "stored": True})


@router.get("/ai/versions")
def list_versions(
    request: Request,
    _reviewer: Annotated[None, Depends(get_reviewer)],
    learning: Annotated[LearningStore, Depends(get_learning)],
):
    try:
        return ok(request, {"versions": learning.list_versions()})
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Version store unavailable") from exc


@router.post("/ai/versions/{version_id}/promote")
def promote_version(
    version_id: VersionId,
    request: Request,
    _reviewer: Annotated[None, Depends(get_reviewer)],
    learning: Annotated[LearningStore, Depends(get_learning)],
):
    try:
        version = learning.promote(version_id)
    except VersionNotFound as exc:
        raise ApiError.not_found(ErrorCode.NOT_FOUND, "Unknown agent version") from exc
    except VersionConflict as exc:
        raise ApiError.conflict(ErrorCode.INVALID_STATE_TRANSITION, str(exc)) from exc
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Version store unavailable") from exc
    return ok(request, {"version": version})


@router.post("/ai/versions/{version_id}/rollback")
def rollback_version(
    version_id: VersionId,
    request: Request,
    _reviewer: Annotated[None, Depends(get_reviewer)],
    learning: Annotated[LearningStore, Depends(get_learning)],
):
    try:
        version = learning.rollback(version_id)
    except VersionNotFound as exc:
        raise ApiError.not_found(ErrorCode.NOT_FOUND, "Unknown agent version") from exc
    except VersionConflict as exc:
        raise ApiError.conflict(ErrorCode.INVALID_STATE_TRANSITION, str(exc)) from exc
    except Exception as exc:
        raise ApiError.unavailable(ErrorCode.DATABASE_UNAVAILABLE, "Version store unavailable") from exc
    return ok(request, {"version": version})
