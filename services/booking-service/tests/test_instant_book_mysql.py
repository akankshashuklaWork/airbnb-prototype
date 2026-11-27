"""Instant-book against a REAL MySQL (docker compose up; host port 3307): 50 handlers at once, one winner.

The reservations, history and outbox rows are real; the availability ledger is the in-process fake from test_actions.
The real property-service is exercised in test_instant_book_e2e.py. Skipped when MySQL is not reachable.
Run from the repo root:
    .venv/bin/python -m pytest services/booking-service/tests/test_instant_book_mysql.py -v
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from app.domain.worker import BookingWorker, PropertyInfo
from app.repository.base import RepositoryUnavailable
from app.repository.reservations_mysql import MySQLReservationRepository
from event_contracts import make_envelope, validate_envelope
from test_actions import FakeLedger
from test_actions_mysql import GROUP, SETTINGS, sql, status_of

TODAY = date.today()


class Directory:
    def __init__(self, property_id: str, host_id: str) -> None:
        self.prop = PropertyInfo(property_id, host_id, "ACTIVE", 6, Decimal("100.00"), Decimal("20.00"), True, "San Jose")

    def get_property(self, property_id):
        return self.prop if property_id == self.prop.property_id else None

    def dates_available(self, *_):
        return True


@pytest.fixture(scope="module")
def mysql_repo():
    repo = MySQLReservationRepository(SETTINGS)
    try:
        repo.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable on {SETTINGS.mysql_host}:{SETTINGS.mysql_port}: {exc}")
    return repo


@pytest.fixture
def ids():
    run = uuid.uuid4().hex[:10]
    made: list[str] = []
    yield {"run": run, "host": f"host-iti-{run}", "properties": made}
    for pid in made:
        sql("DELETE FROM reservations WHERE property_id = %s", (pid,))
        sql("DELETE FROM outbox_events WHERE msg_key = %s", (pid,))
    sql("DELETE FROM processed_events WHERE consumer_group = %s AND idempotency_key LIKE %s", (GROUP, f"%{run}%"))


def request(ids, pid: str, guest_no: int, offset: int = 40, nights: int = 3) -> dict:
    rid = f"reservation-{uuid.uuid4()}"
    start = TODAY + timedelta(days=offset)
    payload = {
        "reservation_id": rid,
        "property_id": pid,
        "guest_id": f"guest-iti-{ids['run']}-{guest_no}",
        "check_in": start.isoformat(),
        "check_out": (start + timedelta(days=nights)).isoformat(),
        "guest_count": 2,
    }
    return make_envelope(
        "booking.requested",
        "reservation",
        rid,
        payload,
        actor_id=payload["guest_id"],
        idempotency_key=f"booking-request-{ids['run']}-{uuid.uuid4().hex[:8]}",
        trace_id=f"trace-{uuid.uuid4()}",
    )


def outbox(pid: str, topic: str) -> list[dict]:
    return [
        json.loads(r["envelope"])
        for r in sql("SELECT envelope FROM outbox_events WHERE msg_key=%s AND topic=%s", (pid, topic))
    ]


def overlapping_confirmed_pairs(pid: str) -> int:
    return sql(
        "SELECT COUNT(*) AS n FROM reservations a JOIN reservations b ON a.property_id = b.property_id "
        "AND a.reservation_id < b.reservation_id AND a.status = 'CONFIRMED' AND b.status = 'CONFIRMED' "
        "AND a.check_in < b.check_out AND b.check_in < a.check_out WHERE a.property_id = %s",
        (pid,),
    )[0]["n"]


def test_an_instant_book_request_is_confirmed_with_row_history_and_event_in_one_transaction(mysql_repo, ids):
    pid = f"property-iti-{ids['run']}"
    ids["properties"].append(pid)
    env = request(ids, pid, 1)
    BookingWorker(mysql_repo, Directory(pid, ids["host"]), GROUP, FakeLedger()).handle(env)
    rid = env["payload"]["reservation_id"]
    row = sql("SELECT status, host_id, row_version FROM reservations WHERE reservation_id=%s", (rid,))[0]
    assert row == {"status": "CONFIRMED", "host_id": ids["host"], "row_version": 1}
    hist = sql(
        "SELECT from_status, to_status, changed_by, reason FROM reservation_status_history WHERE reservation_id=%s", (rid,)
    )
    assert hist == [
        {"from_status": None, "to_status": "CONFIRMED", "changed_by": "system-booking-worker", "reason": "INSTANT_BOOK"}
    ]
    (event,) = outbox(pid, "booking.approved")
    validate_envelope(event, "booking.approved")
    assert event["payload"]["approved_by"] == "system-instant-book" and event["payload"]["instant_book"] is True
    assert not outbox(pid, "booking.pending") and not outbox(pid, "booking.rejected")


@pytest.mark.parametrize("shape", ["same nights", "sliding window"])
def test_fifty_simultaneous_instant_book_requests_never_double_book(mysql_repo, ids, shape):
    """REQ-BOOK-05 on real MySQL: 50 handlers at the same moment (as with several worker instances); three rounds each."""
    for round_no in range(3):
        pid = f"property-iti-{ids['run']}-{shape[:3]}{round_no}"
        ids["properties"].append(pid)
        ledger, errors, barrier = FakeLedger(), [], threading.Barrier(50)
        offsets = (
            [40] * 50 if shape == "same nights" else [40 + (n % 20) for n in range(50)]
        )  # sliding: stays overlap their neighbours

        def go(n, pid=pid, ledger=ledger, barrier=barrier, errors=errors, offsets=offsets):
            try:
                env = request(ids, pid, n, offsets[n])
                barrier.wait()
                BookingWorker(mysql_repo, Directory(pid, ids["host"]), GROUP, ledger).handle(env)
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=go, args=(n,)) for n in range(50)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=120)
        assert not errors, errors[:3]  # no deadlock, no crash
        rows = sql("SELECT reservation_id, status FROM reservations WHERE property_id=%s", (pid,))
        confirmed = [r for r in rows if r["status"] == "CONFIRMED"]
        assert (
            len(rows) == 50 and overlapping_confirmed_pairs(pid) == 0
        )  # every request got an answer; the self-join finds 0
        if shape == "same nights":
            assert len(confirmed) == 1 and sum(r["status"] == "REJECTED" for r in rows) == 49
        assert len(outbox(pid, "booking.approved")) == len(confirmed) >= 1
        assert len(outbox(pid, "booking.approved")) + len(outbox(pid, "booking.rejected")) == 50
        assert {ledger.held[k] for k in ledger.held} == {
            r["reservation_id"] for r in confirmed
        }  # the calendar holds the winners
        for r in rows:  # exactly one history row each: no reservation was written twice
            assert len(sql("SELECT 1 FROM reservation_status_history WHERE reservation_id=%s", (r["reservation_id"],))) == 1


def test_a_failure_after_the_hold_rolls_back_the_rows_and_the_retry_confirms_once(mysql_repo, ids):
    pid = f"property-iti-{ids['run']}"
    ids["properties"].append(pid)
    env, ledger = request(ids, pid, 1), FakeLedger()

    class FailOnce:
        def __init__(self, inner):
            self._inner, self.failed = inner, False

        def __getattr__(self, name):
            return getattr(self._inner, name)

        def save_outcome(self, outcome, group):
            if not self.failed:
                self.failed = True
                raise RuntimeError("database failed after RESERVE")
            return self._inner.save_outcome(outcome, group)

    flaky = FailOnce(mysql_repo)
    worker = BookingWorker(flaky, Directory(pid, ids["host"]), GROUP, ledger)
    with pytest.raises(RuntimeError):
        worker.handle(env)
    rid = env["payload"]["reservation_id"]
    assert not sql("SELECT 1 FROM reservations WHERE reservation_id=%s", (rid,)) and len(ledger.held) == 3  # held, not saved
    worker.handle(env)  # the platform redelivers
    assert status_of(rid) == "CONFIRMED" and len(set(ledger.held.values())) == 1 and ledger.reserve_calls == 2
