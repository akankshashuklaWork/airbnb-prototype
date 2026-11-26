"""US-19 part 2a integration tests: the worker's transaction against a REAL MySQL (docker compose up; host port 3307).

Skipped automatically when MySQL is not reachable. Every test uses its own property and guest ids and the consumer group
"it-booking-worker", and cleans up after itself. Run from the repo root:
    .venv/bin/python -m pytest services/booking-service/tests/test_worker_mysql.py -v
"""

from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal

import pymysql
import pytest
from app.config import BOOKING_DB_NAME, load_settings
from app.domain.worker import BookingWorker, PropertyInfo
from app.repository.base import RepositoryUnavailable
from app.repository.reservations_mysql import MySQLReservationRepository
from event_contracts import make_envelope, validate_envelope

SETTINGS = load_settings()
GROUP = "it-booking-worker"
CHECK_IN = date.today() + timedelta(days=50)
CHECK_OUT = CHECK_IN + timedelta(days=2)


class Directory:
    def __init__(self, prop: PropertyInfo, available: bool = True) -> None:
        self.prop, self.available = prop, available

    def get_property(self, property_id):
        return self.prop

    def dates_available(self, property_id, check_in, check_out):
        return self.available


@pytest.fixture(scope="module")
def repo():
    r = MySQLReservationRepository(SETTINGS)
    try:
        r.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable on {SETTINGS.mysql_host}:{SETTINGS.mysql_port}: {exc}")
    return r


@pytest.fixture
def ids():
    run = uuid.uuid4().hex[:10]
    yield {"property": f"property-itw-{run}", "guest": f"guest-itw-{run}", "run": run}
    conn = pymysql.connect(
        host=SETTINGS.mysql_host,
        port=SETTINGS.mysql_port,
        user=SETTINGS.mysql_user,
        password=SETTINGS.mysql_password,
        database=BOOKING_DB_NAME,
        autocommit=True,
    )
    with conn.cursor() as cur:  # tidy up this test's rows only (history rows go with their reservations)
        cur.execute("DELETE FROM reservations WHERE property_id = %s", (f"property-itw-{run}",))
        cur.execute("DELETE FROM outbox_events WHERE msg_key = %s", (f"property-itw-{run}",))
        cur.execute(
            "DELETE FROM processed_events WHERE consumer_group = %s AND idempotency_key LIKE %s", (GROUP, f"%{run}%")
        )
    conn.close()


def query(sql, args=()):
    conn = pymysql.connect(
        host=SETTINGS.mysql_host,
        port=SETTINGS.mysql_port,
        user=SETTINGS.mysql_user,
        password=SETTINGS.mysql_password,
        database=BOOKING_DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
    )
    with conn.cursor() as cur:
        cur.execute(sql, args)
        rows = cur.fetchall()
    conn.close()
    return rows


def requested(ids, **over):
    rid = f"reservation-{uuid.uuid4()}"
    payload = {
        "reservation_id": rid,
        "property_id": ids["property"],
        "guest_id": ids["guest"],
        "check_in": CHECK_IN.isoformat(),
        "check_out": CHECK_OUT.isoformat(),
        "guest_count": 2,
        **over,
    }
    return make_envelope(
        "booking.requested",
        "reservation",
        rid,
        payload,
        actor_id=ids["guest"],
        idempotency_key=f"booking-request-{ids['run']}-{uuid.uuid4().hex[:8]}",
        trace_id=f"trace-{uuid.uuid4()}",
    )


def worker(repo, ids, *, available=True, status="ACTIVE", capacity=4):
    prop = PropertyInfo(ids["property"], "host-itw-1", status, capacity, Decimal("120.00"), Decimal("25.00"))
    return BookingWorker(repo, Directory(prop, available), GROUP)


def test_a_pending_request_writes_reservation_history_and_outbox_together(repo, ids):
    env = requested(ids)
    worker(repo, ids).handle(env)
    rid = env["payload"]["reservation_id"]
    res = query(
        "SELECT status, host_id, idempotency_key, trace_id, price_breakdown FROM reservations WHERE reservation_id=%s",
        (rid,),
    )
    assert len(res) == 1 and res[0]["status"] == "PENDING" and res[0]["host_id"] == "host-itw-1"
    assert res[0]["idempotency_key"] == env["idempotency_key"] and res[0]["trace_id"] == env["trace_id"]
    hist = query("SELECT from_status, to_status, changed_by FROM reservation_status_history WHERE reservation_id=%s", (rid,))
    assert hist == [{"from_status": None, "to_status": "PENDING", "changed_by": "system-booking-worker"}]
    out = query("SELECT topic, msg_key, envelope, published_at FROM outbox_events WHERE msg_key=%s", (ids["property"],))
    assert len(out) == 1 and out[0]["topic"] == "booking.pending" and out[0]["published_at"] is None  # the relay sends it
    import json

    validate_envelope(json.loads(out[0]["envelope"]), "booking.pending")
    assert query(
        "SELECT 1 FROM processed_events WHERE consumer_group=%s AND idempotency_key=%s", (GROUP, env["idempotency_key"])
    )


def test_a_rejection_is_saved_too(repo, ids):
    env = requested(ids, guest_count=9)
    worker(repo, ids, capacity=4).handle(env)
    res = query("SELECT status FROM reservations WHERE reservation_id=%s", (env["payload"]["reservation_id"],))
    assert res == [{"status": "REJECTED"}]
    hist = query(
        "SELECT reason FROM reservation_status_history WHERE reservation_id=%s", (env["payload"]["reservation_id"],)
    )
    assert hist == [{"reason": "CAPACITY_EXCEEDED"}]
    assert query("SELECT topic FROM outbox_events WHERE msg_key=%s", (ids["property"],)) == [{"topic": "booking.rejected"}]


def test_redelivery_of_the_same_message_adds_nothing(repo, ids):
    env = requested(ids)
    w = worker(repo, ids)
    w.handle(env)
    w.handle(env)
    w.handle(env)
    assert len(query("SELECT 1 FROM reservations WHERE property_id=%s", (ids["property"],))) == 1
    assert len(query("SELECT 1 FROM outbox_events WHERE msg_key=%s", (ids["property"],))) == 1
    assert (
        len(
            query(
                "SELECT 1 FROM processed_events WHERE consumer_group=%s AND idempotency_key=%s",
                (GROUP, env["idempotency_key"]),
            )
        )
        == 1
    )


def test_ten_workers_handling_one_message_at_once_make_exactly_one_reservation(repo, ids):
    env = requested(ids)
    barrier = threading.Barrier(10)

    def attempt(_):
        barrier.wait()
        worker(repo, ids).handle(env)

    with ThreadPoolExecutor(10) as pool:
        list(pool.map(attempt, range(10)))  # none may raise: a duplicate is skipped, not an error
    assert len(query("SELECT 1 FROM reservations WHERE property_id=%s", (ids["property"],))) == 1
    assert len(query("SELECT 1 FROM outbox_events WHERE msg_key=%s", (ids["property"],))) == 1
    assert (
        len(query("SELECT 1 FROM reservation_status_history WHERE reservation_id=%s", (env["payload"]["reservation_id"],)))
        == 1
    )


def test_a_failure_in_the_middle_of_the_transaction_saves_nothing(repo, ids):
    env = requested(ids)
    w = worker(repo, ids)
    real = w._repo.save_outcome

    def poisoned(outcome, group):  # the reservation and history rows are written, then the outbox write blows up
        from dataclasses import replace

        return real(replace(outcome, event={"unserialisable": {1, 2, 3}}), group)  # a set cannot be JSON-encoded

    w._repo = type(
        "R",
        (),
        {
            "save_outcome": staticmethod(poisoned),
            "guest_has_overlapping_reservation": staticmethod(repo.guest_has_overlapping_reservation),
            "has_ai_approval": staticmethod(repo.has_ai_approval),
        },
    )()
    with pytest.raises(TypeError):
        w.handle(env)
    rid = env["payload"]["reservation_id"]
    assert not query("SELECT 1 FROM reservations WHERE reservation_id=%s", (rid,))
    assert not query("SELECT 1 FROM reservation_status_history WHERE reservation_id=%s", (rid,))
    assert not query("SELECT 1 FROM outbox_events WHERE msg_key=%s", (ids["property"],))
    assert not query(
        "SELECT 1 FROM processed_events WHERE consumer_group=%s AND idempotency_key=%s", (GROUP, env["idempotency_key"])
    )
    worker(repo, ids).handle(env)  # nothing was marked done, so the redelivery works
    assert len(query("SELECT 1 FROM reservations WHERE reservation_id=%s", (rid,))) == 1


def test_duplicate_detection_uses_the_real_table(repo, ids):
    first = requested(ids)
    worker(repo, ids).handle(first)
    second = requested(ids)  # same guest, property and dates under a different key
    worker(repo, ids).handle(second)
    rows = query(
        "SELECT status FROM reservations WHERE property_id=%s ORDER BY booking_datetime, status", (ids["property"],)
    )
    assert sorted(r["status"] for r in rows) == ["PENDING", "REJECTED"]
    assert query(
        "SELECT reason FROM reservation_status_history WHERE reservation_id=%s", (second["payload"]["reservation_id"],)
    ) == [{"reason": "DUPLICATE_REQUEST"}]


def test_ai_booking_needs_an_approval_row(repo, ids):
    task = f"task-itw-{ids['run']}"
    env = requested(ids, ai_task_id=task)
    worker(repo, ids).handle(env)
    assert query("SELECT status FROM reservations WHERE reservation_id=%s", (env["payload"]["reservation_id"],)) == [
        {"status": "REJECTED"}
    ]
    conn = pymysql.connect(
        host=SETTINGS.mysql_host,
        port=SETTINGS.mysql_port,
        user=SETTINGS.mysql_user,
        password=SETTINGS.mysql_password,
        database=BOOKING_DB_NAME,
        autocommit=True,
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO ai_approvals (task_id, approval_id, decision, recommended_property_id, decided_by, decided_at)"
                " VALUES (%s,%s,'APPROVED_AS_IS',%s,%s,NOW(3))",
                (task, f"approval-{ids['run']}", ids["property"], ids["guest"]),
            )
        env2 = requested(
            ids,
            ai_task_id=task,
            check_in=(CHECK_IN + timedelta(days=10)).isoformat(),
            check_out=(CHECK_OUT + timedelta(days=10)).isoformat(),
        )
        worker(repo, ids).handle(env2)
        assert query("SELECT status FROM reservations WHERE reservation_id=%s", (env2["payload"]["reservation_id"],)) == [
            {"status": "PENDING"}
        ]
    finally:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM ai_approvals WHERE task_id=%s", (task,))
        conn.close()
