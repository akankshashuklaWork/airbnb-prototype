from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pymysql
import pytest
from app.config import BOOKING_DB_NAME, load_settings
from app.domain.ai_approvals import AiApprovalRecorder
from app.domain.worker import BookingWorker
from app.repository.base import RepositoryUnavailable
from app.repository.reservations_memory import InMemoryReservationRepository
from app.repository.reservations_mysql import MySQLReservationRepository
from event_contracts import make_envelope, validate_envelope
from platform_kit import PermanentError
from test_worker import PROPERTY, FakeDirectory, requested

T0 = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def approval(task_id, decision="APPROVED_AS_IS", property_id=PROPERTY, at=T0):
    envelope = make_envelope(
        "ai.results.approval", "ai_task", task_id,
        {"task_id": task_id, "approval_id": f"approval-{uuid.uuid4()}", "decision": decision,
         "recommended_property_id": property_id, "decided_by": "guest-1"},
        actor_id="guest-1", idempotency_key=f"ai.results.approval-{task_id}-{uuid.uuid4()}",
        trace_id=f"trace-{uuid.uuid4()}",
    )
    envelope["timestamp"] = at.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return envelope


@pytest.fixture
def repo():
    return InMemoryReservationRepository()


def booking_status(repo, task_id):
    BookingWorker(repo, FakeDirectory()).handle(requested(ai_task_id=task_id))
    reservation = next(r for r in repo.reservations.values())
    return reservation.status, reservation.reason


def test_the_approval_event_matches_the_contract():
    validate_envelope(approval("task-1"), "ai.results")


def test_a_recorded_approval_lets_the_ai_booking_through(repo):
    AiApprovalRecorder(repo).handle(approval("task-1"))
    assert booking_status(repo, "task-1") == ("PENDING", None)


def test_without_the_approval_event_the_ai_booking_is_still_rejected(repo):
    assert booking_status(repo, "task-1") == ("REJECTED", "INVALID_AI_APPROVAL")


def test_an_edited_recommendation_counts_and_a_rejected_one_does_not(repo):
    AiApprovalRecorder(repo).handle(approval("task-1", decision="EDITED"))
    AiApprovalRecorder(repo).handle(approval("task-2", decision="REJECTED"))
    assert repo.has_ai_approval("task-1", PROPERTY) and not repo.has_ai_approval("task-2", PROPERTY)


def test_the_latest_decision_wins_even_if_an_older_one_arrives_later(repo):
    recorder = AiApprovalRecorder(repo)
    recorder.handle(approval("task-1", at=T0 + timedelta(minutes=1)))
    recorder.handle(approval("task-1", decision="REJECTED", at=T0))
    assert repo.has_ai_approval("task-1", PROPERTY)
    recorder.handle(approval("task-1", decision="REJECTED", at=T0 + timedelta(minutes=2)))
    assert not repo.has_ai_approval("task-1", PROPERTY)


def test_other_ai_results_are_ignored_and_an_unknown_decision_is_permanent(repo):
    final = make_envelope("ai.results.final", "ai_task", "task-1", {"task_id": "task-1"}, actor_id="agent-chair",
                          idempotency_key="final-task-1", trace_id=f"trace-{uuid.uuid4()}")
    AiApprovalRecorder(repo).handle(final)
    assert repo.approval_rows == {}
    with pytest.raises(PermanentError, match="unknown approval decision"):
        AiApprovalRecorder(repo).handle(approval("task-1", decision="MAYBE"))


@pytest.fixture(scope="module")
def mysql_repo():
    settings = load_settings()
    store = MySQLReservationRepository(settings)
    try:
        store.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable on {settings.mysql_host}:{settings.mysql_port}: {exc}")
    return store


@pytest.fixture
def task_id():
    task = f"task-it-approval-{uuid.uuid4().hex[:10]}"
    yield task
    settings = load_settings()
    conn = pymysql.connect(host=settings.mysql_host, port=settings.mysql_port, user=settings.mysql_user,
                           password=settings.mysql_password, database=BOOKING_DB_NAME, autocommit=True)
    with conn.cursor() as cur:
        cur.execute("DELETE FROM ai_approvals WHERE task_id=%s", (task,))
    conn.close()


def test_mysql_stores_the_approval_and_keeps_the_latest_decision(mysql_repo, task_id):
    recorder = AiApprovalRecorder(mysql_repo)
    recorder.handle(approval(task_id, at=T0 + timedelta(minutes=1)))
    assert mysql_repo.has_ai_approval(task_id, PROPERTY)
    assert not mysql_repo.has_ai_approval(task_id, "property-other")
    recorder.handle(approval(task_id, decision="REJECTED", at=T0))
    assert mysql_repo.has_ai_approval(task_id, PROPERTY)
    recorder.handle(approval(task_id, decision="REJECTED", at=T0 + timedelta(minutes=2)))
    assert not mysql_repo.has_ai_approval(task_id, PROPERTY)
