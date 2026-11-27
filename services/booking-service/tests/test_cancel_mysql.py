"""US-20 part C integration tests: cancel against a REAL MySQL (docker compose up; host port 3307).

Reservations, history, outbox and idempotency rows are real; the availability ledger is the in-process fake from test_actions
(the real property-service is exercised in test_cancel_e2e.py). Skipped when MySQL is not reachable. Run from the repo root:
    .venv/bin/python -m pytest services/booking-service/tests/test_cancel_mysql.py -v
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import UTC, date, datetime, timedelta

import pymysql
import pytest
from app.main import create_booking_app
from app.repository.base import RepositoryUnavailable
from app.repository.mysql import MySQLIdempotencyRepository
from app.repository.reservations_mysql import MySQLReservationRepository
from event_contracts import validate_envelope
from fastapi.testclient import TestClient
from test_actions import FakeLedger
from test_actions_mysql import GROUP, SETTINGS, Directory, book, sql, status_of, token

TODAY = date.today()
CHECK_IN = TODAY + timedelta(days=30)
START = datetime(CHECK_IN.year, CHECK_IN.month, CHECK_IN.day, tzinfo=UTC)


@pytest.fixture(scope="module")
def mysql_repo():
    repo = MySQLReservationRepository(SETTINGS)
    try:
        repo.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable on {SETTINGS.mysql_host}:{SETTINGS.mysql_port}: {exc}")
    return repo


def client_for(repo, ids, ledger, hours_before: float = 100) -> TestClient:
    app = create_booking_app(
        MySQLIdempotencyRepository(SETTINGS),
        None,
        SETTINGS,
        repo,
        Directory(ids["property"], ids["host"]),
        ledger,
        lambda: START - timedelta(hours=hours_before),
    )
    return TestClient(app, raise_server_exceptions=False)


def cancel(client, rid, who, reason=None, key=None):
    body = {"reservation_id": rid} | ({"reason": reason} if reason is not None else {})
    return client.post(
        "/bookings/cancel", json=body, headers={**token(*who), "Idempotency-Key": key or f"it-{uuid.uuid4()}"}
    )


def guest_of(ids, n: int) -> tuple[str, str]:
    return f"guest-ita-{ids['run']}-{n}", "guest"


def confirm(rid: str) -> None:
    sql("UPDATE reservations SET status='CONFIRMED' WHERE reservation_id=%s", (rid,))


def outbox(property_id: str) -> list[dict]:
    return [
        json.loads(r["envelope"])
        for r in sql("SELECT envelope FROM outbox_events WHERE msg_key=%s AND topic='booking.cancelled'", (property_id,))
    ]


@pytest.fixture
def ids():
    run = uuid.uuid4().hex[:10]
    yield {"run": run, "property": f"property-ita-{run}", "host": f"host-ita-{run}", "extra_properties": []}
    sql("DELETE FROM reservations WHERE property_id = %s", (f"property-ita-{run}",))
    sql("DELETE FROM outbox_events WHERE msg_key = %s", (f"property-ita-{run}",))
    sql("DELETE FROM processed_events WHERE consumer_group = %s AND idempotency_key LIKE %s", (GROUP, f"%{run}%"))


@pytest.fixture(autouse=True)
def _cleanup_idempotency(ids):
    yield
    sql("DELETE FROM api_idempotency WHERE actor_id LIKE %s OR actor_id = %s", (f"guest-ita-{ids['run']}%", ids["host"]))


# --------------------------------------------------------------------------------------------------------------- tests
def test_a_guest_cancelling_a_pending_request_writes_row_history_and_event_together(mysql_repo, ids):
    rid = book(mysql_repo, ids, 1, 30)
    r = cancel(client_for(mysql_repo, ids, FakeLedger()), rid, guest_of(ids, 1), reason="Changed my mind")
    assert r.status_code == 200 and r.json()["data"]["status"] == "CANCELLED"
    row = sql(
        "SELECT status, row_version, cancelled_by, cancellation_reason FROM reservations WHERE reservation_id=%s", (rid,)
    )[0]
    assert row == {
        "status": "CANCELLED",
        "row_version": 2,
        "cancelled_by": "guest",
        "cancellation_reason": "Changed my mind",
    }
    hist = sql(
        "SELECT from_status, to_status, changed_by FROM reservation_status_history "
        "WHERE reservation_id=%s ORDER BY history_id",
        (rid,),
    )
    assert [(h["from_status"], h["to_status"]) for h in hist] == [(None, "PENDING"), ("PENDING", "CANCELLED")]
    (event,) = outbox(ids["property"])
    validate_envelope(event, "booking.cancelled")
    assert event["payload"]["previous_status"] == "PENDING" and event["payload"]["cancelled_by"] == "guest"


def test_a_host_cancels_a_confirmed_stay_and_the_database_keeps_the_reason(mysql_repo, ids):
    rid = book(mysql_repo, ids, 1, 30)
    confirm(rid)
    ledger = FakeLedger()
    for night in FakeLedger.nights(CHECK_IN, CHECK_IN + timedelta(days=3)):
        ledger.held[(ids["property"], night)] = rid
    r = cancel(client_for(mysql_repo, ids, ledger, hours_before=1), rid, (ids["host"], "host"), reason="Pipe burst")
    assert r.status_code == 200 and ledger.held == {}
    row = sql("SELECT status, cancelled_by, cancellation_reason FROM reservations WHERE reservation_id=%s", (rid,))[0]
    assert row == {"status": "CANCELLED", "cancelled_by": "host", "cancellation_reason": "Pipe burst"}
    (event,) = outbox(ids["property"])
    assert event["payload"]["previous_status"] == "CONFIRMED" and event["payload"]["nights_released"] is True


def test_the_database_itself_refuses_a_host_cancellation_without_a_reason(mysql_repo, ids):
    """Defence in depth: even a buggy caller cannot store 'cancelled by host' with no reason (chk_res_host_cancel_reason)."""
    rid = book(mysql_repo, ids, 1, 30)
    with pytest.raises(pymysql.err.OperationalError) as refused:  # MySQL reports a failed CHECK as error 3819
        sql("UPDATE reservations SET status='CANCELLED', cancelled_by='host' WHERE reservation_id=%s", (rid,))
    assert refused.value.args[0] == 3819
    with pytest.raises(
        pymysql.err.OperationalError
    ) as refused2:  # and CANCELLED needs a 'cancelled_by' at all (chk_res_cancel)
        sql("UPDATE reservations SET status='CANCELLED' WHERE reservation_id=%s", (rid,))
    assert refused2.value.args[0] == 3819
    assert status_of(rid) == "PENDING"


def test_the_window_uses_the_clock_on_real_rows(mysql_repo, ids):
    rid = book(mysql_repo, ids, 1, 30)
    confirm(rid)
    refused = cancel(client_for(mysql_repo, ids, FakeLedger(), hours_before=47), rid, guest_of(ids, 1))
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "CANCELLATION_WINDOW_CLOSED"
    assert status_of(rid) == "CONFIRMED" and not outbox(ids["property"])
    assert cancel(client_for(mysql_repo, ids, FakeLedger(), hours_before=49), rid, guest_of(ids, 1)).status_code == 200


def test_a_failure_part_way_rolls_back_and_nothing_is_cancelled(mysql_repo, ids):
    rid = book(mysql_repo, ids, 1, 30)

    class FailOnEvent:
        def __init__(self, inner):
            self._inner = inner

        def __getattr__(self, name):
            return getattr(self._inner, name)

        def transaction(self):
            outer = self._inner.transaction()

            class Ctx:
                def __enter__(_):
                    tx = outer.__enter__()
                    tx.add_event = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("database failed writing the event"))
                    return tx

                def __exit__(_, *exc):
                    return outer.__exit__(*exc)

            return Ctx()

    r = cancel(client_for(FailOnEvent(mysql_repo), ids, FakeLedger()), rid, guest_of(ids, 1))
    assert r.status_code == 500
    row = sql("SELECT status, row_version, cancelled_by FROM reservations WHERE reservation_id=%s", (rid,))[0]
    assert row == {"status": "PENDING", "row_version": 1, "cancelled_by": None}  # rolled back, including the version
    assert len(sql("SELECT 1 FROM reservation_status_history WHERE reservation_id=%s", (rid,))) == 1 and not outbox(
        ids["property"]
    )
    assert cancel(client_for(mysql_repo, ids, FakeLedger()), rid, guest_of(ids, 1)).status_code == 200  # nothing stuck


def test_a_release_failure_is_finished_by_repeating_the_same_request_through_the_real_idempotency_table(mysql_repo, ids):
    rid = book(mysql_repo, ids, 1, 30)
    confirm(rid)
    ledger = FakeLedger()
    for night in FakeLedger.nights(CHECK_IN, CHECK_IN + timedelta(days=3)):
        ledger.held[(ids["property"], night)] = rid
    client, key = client_for(mysql_repo, ids, ledger), f"it-{uuid.uuid4()}"
    ledger.down = True
    first = cancel(client, rid, guest_of(ids, 1), key=key)
    assert first.status_code == 503 and status_of(rid) == "CANCELLED"
    saved = sql("SELECT status_code, response_body FROM api_idempotency WHERE idem_key=%s", (key,))[0]
    assert (
        saved["status_code"] == 202 and json.loads(saved["response_body"])["release_pending"] is True
    )  # remembered, not lost
    ledger.down = False
    second = cancel(client, rid, guest_of(ids, 1), key=key)
    assert second.status_code == 200 and ledger.held == {} and len(outbox(ids["property"])) == 1
    final = sql("SELECT status_code, response_body FROM api_idempotency WHERE idem_key=%s", (key,))[0]
    assert final["status_code"] == 200 and "release_pending" not in json.loads(
        final["response_body"]
    )  # the record was updated


@pytest.mark.parametrize("who", ["guest and host together", "ten guests together"])
def test_simultaneous_cancellations_of_one_reservation_cancel_it_exactly_once(mysql_repo, ids, who):
    rid = book(mysql_repo, ids, 1, 30)
    confirm(rid)
    n = 2 if who == "guest and host together" else 10
    ledger = FakeLedger()
    for night in FakeLedger.nights(CHECK_IN, CHECK_IN + timedelta(days=3)):
        ledger.held[(ids["property"], night)] = rid
    answers, barrier = [], threading.Barrier(n)

    def attempt(i):
        client = client_for(mysql_repo, ids, ledger)
        barrier.wait()
        caller, reason = (
            ((ids["host"], "host"), "Closed") if (who == "guest and host together" and i == 1) else (guest_of(ids, 1), None)
        )
        answers.append(cancel(client, rid, caller, reason=reason).status_code)

    threads = [threading.Thread(target=attempt, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)
    assert sorted(answers) == [200] + [409] * (n - 1), (
        answers
    )  # one cancellation, everyone else told it is already cancelled
    assert status_of(rid) == "CANCELLED" and len(outbox(ids["property"])) == 1
    assert (
        len(sql("SELECT 1 FROM reservation_status_history WHERE reservation_id=%s AND to_status='CANCELLED'", (rid,))) == 1
    )
    assert sql("SELECT row_version FROM reservations WHERE reservation_id=%s", (rid,))[0]["row_version"] == 2  # bumped once
    assert ledger.held == {}
