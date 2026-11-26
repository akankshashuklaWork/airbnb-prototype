"""US-20 part B integration tests: approve/decline against a REAL MySQL (docker compose up; host port 3307).

The reservations, history and outbox rows are real; only the availability ledger is the in-process fake from test_actions
(the real property-service is exercised in test_approve_e2e.py). Skipped when MySQL is not reachable. Run from the repo root:
    .venv/bin/python -m pytest services/booking-service/tests/test_actions_mysql.py -v
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from datetime import date, timedelta
from decimal import Decimal

import jwt
import pymysql
import pytest
from app.config import BOOKING_DB_NAME, Settings, load_settings
from app.domain.worker import BookingWorker, PropertyInfo
from app.main import create_booking_app
from app.repository.base import RepositoryUnavailable
from app.repository.memory import InMemoryIdempotencyRepository
from app.repository.reservations_mysql import MySQLReservationRepository
from event_contracts import make_envelope, validate_envelope
from fastapi.testclient import TestClient
from test_actions import FakeLedger

SETTINGS = Settings(**{**load_settings().__dict__, "jwt_secret": "actions-secret-0123456789-abcdefghijklmnop"})
GROUP = "it-actions-worker"
TODAY = date.today()


class Directory:
    def __init__(self, property_id: str, host_id: str) -> None:
        self.prop = PropertyInfo(property_id, host_id, "ACTIVE", 6, Decimal("100.00"), Decimal("20.00"), city="San Jose")

    def get_property(self, property_id):
        return self.prop if property_id == self.prop.property_id else None

    def dates_available(self, *_):
        return True


def token(sub: str, role: str) -> dict[str, str]:
    now = int(time.time())
    return {
        "Authorization": "Bearer "
        + jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600}, SETTINGS.jwt_secret, algorithm="HS256")
    }


def sql(statement: str, args=()) -> list[dict]:
    conn = pymysql.connect(
        host=SETTINGS.mysql_host,
        port=SETTINGS.mysql_port,
        user=SETTINGS.mysql_user,
        password=SETTINGS.mysql_password,
        database=BOOKING_DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )
    with conn.cursor() as cur:
        cur.execute(statement, args)
        rows = cur.fetchall()
    conn.close()
    return list(rows)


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
    yield {"run": run, "property": f"property-ita-{run}", "host": f"host-ita-{run}", "extra_properties": made}
    for pid in [f"property-ita-{run}", *made]:
        sql("DELETE FROM reservations WHERE property_id = %s", (pid,))
        sql("DELETE FROM outbox_events WHERE msg_key = %s", (pid,))
    sql("DELETE FROM processed_events WHERE consumer_group = %s AND idempotency_key LIKE %s", (GROUP, f"%{run}%"))


def book(repo, ids, guest_no: int, start_offset: int = 30, nights: int = 3, property_id: str | None = None) -> str:
    """One PENDING reservation through the real worker; every call is a different guest, so overlaps are allowed."""
    pid = property_id or ids["property"]
    rid = f"reservation-{uuid.uuid4()}"
    start = TODAY + timedelta(days=start_offset)
    payload = {
        "reservation_id": rid,
        "property_id": pid,
        "guest_id": f"guest-ita-{ids['run']}-{guest_no}",
        "check_in": start.isoformat(),
        "check_out": (start + timedelta(days=nights)).isoformat(),
        "guest_count": 2,
    }
    env = make_envelope(
        "booking.requested",
        "reservation",
        rid,
        payload,
        actor_id=payload["guest_id"],
        idempotency_key=f"booking-request-{ids['run']}-{uuid.uuid4().hex[:8]}",
        trace_id=f"trace-{uuid.uuid4()}",
    )
    BookingWorker(repo, Directory(pid, ids["host"]), GROUP).handle(env)
    return rid


def app_client(repo, ids, ledger) -> TestClient:
    app = create_booking_app(
        InMemoryIdempotencyRepository(), None, SETTINGS, repo, Directory(ids["property"], ids["host"]), ledger
    )
    return TestClient(app, raise_server_exceptions=False)


def act(client, action, body, who, key=None):
    return client.post(
        f"/bookings/{action}", json=body, headers={**token(*who), "Idempotency-Key": key or f"it-{uuid.uuid4()}"}
    )


def status_of(rid: str) -> str:
    return sql("SELECT status FROM reservations WHERE reservation_id=%s", (rid,))[0]["status"]


def outbox(property_id: str, topic: str) -> list[dict]:
    rows = sql("SELECT envelope FROM outbox_events WHERE msg_key=%s AND topic=%s", (property_id, topic))
    return [json.loads(r["envelope"]) for r in rows]


def overlapping_confirmed_pairs(property_id: str) -> int:
    """REQ-BOOK-05: the self-join that must find nothing."""
    return sql(
        "SELECT COUNT(*) AS n FROM reservations a JOIN reservations b ON a.property_id = b.property_id "
        "AND a.reservation_id < b.reservation_id AND a.status = 'CONFIRMED' AND b.status = 'CONFIRMED' "
        "AND a.check_in < b.check_out AND b.check_in < a.check_out WHERE a.property_id = %s",
        (property_id,),
    )[0]["n"]


# --------------------------------------------------------------------------------------------------------------- tests
def test_approve_writes_confirmed_history_and_event_in_one_transaction(mysql_repo, ids):
    rid = book(mysql_repo, ids, 1)
    ledger = FakeLedger()
    r = act(app_client(mysql_repo, ids, ledger), "approve", {"reservation_id": rid}, (ids["host"], "host"))
    assert r.status_code == 200 and r.json()["data"]["status"] == "CONFIRMED" and r.json()["data"]["row_version"] == 2
    row = sql("SELECT status, row_version FROM reservations WHERE reservation_id=%s", (rid,))[0]
    assert (row["status"], row["row_version"]) == ("CONFIRMED", 2)
    hist = sql(
        "SELECT from_status, to_status, changed_by FROM reservation_status_history "
        "WHERE reservation_id=%s ORDER BY history_id",
        (rid,),
    )
    assert [(h["from_status"], h["to_status"]) for h in hist] == [(None, "PENDING"), ("PENDING", "CONFIRMED")]
    assert hist[-1]["changed_by"] == ids["host"]
    (event,) = outbox(ids["property"], "booking.approved")
    validate_envelope(event, "booking.approved")
    assert event["payload"]["total"] == 350.0 and event["payload"]["city"] == "San Jose"  # 3 x 100 + 20 cleaning + 30 fee
    assert set(ledger.held.values()) == {rid} and len(ledger.held) == 3  # its three nights are held


def test_approving_auto_declines_the_overlapping_pending_requests(mysql_repo, ids):
    winner = book(mysql_repo, ids, 1, 30)
    overlapping = [book(mysql_repo, ids, 2, 30), book(mysql_repo, ids, 3, 32)]
    apart = book(mysql_repo, ids, 4, 33)  # starts the day the winner leaves
    other_property = f"property-ita-{ids['run']}-other"
    ids["extra_properties"].append(other_property)
    elsewhere = book(mysql_repo, ids, 5, 30, property_id=other_property)
    assert (
        act(
            app_client(mysql_repo, ids, FakeLedger()), "approve", {"reservation_id": winner}, (ids["host"], "host")
        ).status_code
        == 200
    )
    assert [status_of(r) for r in (winner, *overlapping, apart, elsewhere)] == [
        "CONFIRMED",
        "DECLINED",
        "DECLINED",
        "PENDING",
        "PENDING",
    ]
    declined = outbox(ids["property"], "booking.declined")
    assert sorted(e["payload"]["reservation_id"] for e in declined) == sorted(overlapping)
    assert {e["payload"]["reason_code"] for e in declined} == {"DATES_NO_LONGER_AVAILABLE"}
    assert len(outbox(ids["property"], "booking.approved")) == 1
    reasons = sql(
        "SELECT reason, changed_by FROM reservation_status_history WHERE reservation_id=%s AND to_status='DECLINED'",
        (overlapping[0],),
    )
    assert reasons == [{"reason": "DATES_NO_LONGER_AVAILABLE", "changed_by": "system-auto-decline"}]


def test_a_failure_part_way_through_rolls_back_every_change_and_keeps_the_hold_for_the_retry(mysql_repo, ids):
    winner, a, b = book(mysql_repo, ids, 1), book(mysql_repo, ids, 2), book(mysql_repo, ids, 3)
    before = {r: status_of(r) for r in (winner, a, b)}
    events_before = len(sql("SELECT 1 FROM outbox_events WHERE msg_key=%s", (ids["property"],)))
    ledger = FakeLedger()

    class FailingOnSecondEvent:
        """The real repository, except the third outbox write (approved, declined A, declined B) fails."""

        def __init__(self, inner):
            self._inner = inner

        def __getattr__(self, name):
            return getattr(self._inner, name)

        def transaction(self):
            outer = self._inner.transaction()

            class Ctx:
                def __enter__(_):
                    tx = outer.__enter__()
                    real, count = tx.add_event, {"n": 0}

                    def add_event(topic, key, envelope):
                        count["n"] += 1
                        if count["n"] == 3:
                            raise RuntimeError("the database failed on the third event")
                        real(topic, key, envelope)

                    tx.add_event = add_event
                    return tx

                def __exit__(_, *exc):
                    return outer.__exit__(*exc)

            return Ctx()

    r = act(
        app_client(FailingOnSecondEvent(mysql_repo), ids, ledger),
        "approve",
        {"reservation_id": winner},
        (ids["host"], "host"),
    )
    assert r.status_code == 500
    assert {x: status_of(x) for x in (winner, a, b)} == before  # nothing confirmed, nothing declined
    assert len(sql("SELECT 1 FROM outbox_events WHERE msg_key=%s", (ids["property"],))) == events_before
    assert len(sql("SELECT 1 FROM reservation_status_history WHERE reservation_id=%s", (winner,))) == 1
    assert ledger.release_calls == [] and set(ledger.held.values()) == {winner}  # the hold stays for the retry
    retry = act(app_client(mysql_repo, ids, ledger), "approve", {"reservation_id": winner}, (ids["host"], "host"))
    assert retry.status_code == 200 and status_of(winner) == "CONFIRMED"  # RESERVE was idempotent: it simply went on
    assert [status_of(x) for x in (a, b)] == ["DECLINED", "DECLINED"]


def test_decline_writes_one_history_row_and_one_event(mysql_repo, ids):
    rid = book(mysql_repo, ids, 1)
    r = act(
        app_client(mysql_repo, ids, FakeLedger()),
        "decline",
        {"reservation_id": rid, "reason": "Closed that week"},
        (ids["host"], "host"),
    )
    assert r.status_code == 200 and status_of(rid) == "DECLINED"
    assert sql(
        "SELECT to_status, reason FROM reservation_status_history WHERE reservation_id=%s ORDER BY history_id", (rid,)
    ) == [{"to_status": "PENDING", "reason": None}, {"to_status": "DECLINED", "reason": "Closed that week"}]
    (event,) = outbox(ids["property"], "booking.declined")
    assert event["payload"]["reason_code"] == "HOST_DECLINED" and event["payload"]["reason"] == "Closed that week"


@pytest.mark.parametrize("shape", ["same nights", "sliding window"])
def test_ten_concurrent_approvals_never_confirm_two_overlapping_stays(mysql_repo, ids, shape):
    """REQ-BOOK-05 on real row locks: ten hosts' clicks at once; three rounds to shake out deadlocks."""
    for round_no in range(3):
        pid = f"property-ita-{ids['run']}-{shape[:3]}{round_no}"
        ids["extra_properties"].append(pid)
        offsets = (
            [30] * 10 if shape == "same nights" else [30 + i for i in range(10)]
        )  # sliding: each overlaps its neighbours
        rids = [book(mysql_repo, ids, n, off, property_id=pid) for n, off in enumerate(offsets)]
        ledger, answers, barrier = FakeLedger(), [], threading.Barrier(10)

        def approve(rid, pid=pid, ledger=ledger, barrier=barrier, answers=answers):
            client = TestClient(
                create_booking_app(
                    InMemoryIdempotencyRepository(), None, SETTINGS, mysql_repo, Directory(pid, ids["host"]), ledger
                ),
                raise_server_exceptions=False,
            )
            barrier.wait()
            answers.append(act(client, "approve", {"reservation_id": rid}, (ids["host"], "host")).status_code)

        threads = [threading.Thread(target=approve, args=(rid,)) for rid in rids]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)
        statuses = [status_of(r) for r in rids]
        assert set(answers) <= {200, 409} and 500 not in answers, answers  # no deadlock errors, no crashes
        assert overlapping_confirmed_pairs(pid) == 0  # the self-join finds nothing
        assert statuses.count("CONFIRMED") == answers.count(200) >= 1
        if shape == "same nights":
            assert sorted(answers) == [200] + [409] * 9 and statuses.count("DECLINED") == 9
        assert len(outbox(pid, "booking.approved")) == statuses.count("CONFIRMED")
        for rid, status in zip(rids, statuses, strict=True):  # every reservation has exactly the history its status implies
            n = len(sql("SELECT 1 FROM reservation_status_history WHERE reservation_id=%s", (rid,)))
            assert n == (1 if status == "PENDING" else 2), (rid, status, n)
