"""US-20 part B2: approve/decline END-TO-END against the REAL property-service ledger, real MySQL and real Kafka.

    host -> POST /bookings/approve -> RESERVE over HTTP (real property-service, one row per property-night in its MySQL)
         -> booking_db transaction -> outbox relay -> Kafka booking.approved / booking.declined

This is the core-challenge #1 evidence: the race is decided by the REAL calendar, not by a fake. Skipped when MySQL or
Kafka is not reachable. Needs `make up && make topics`. Run from the repo root:
    .venv/bin/python -m pytest services/booking-service/tests/test_approve_e2e.py -v -s
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import date, timedelta

import httpx
import pytest
from app.clients.property_client import HttpPropertyDirectory
from app.clients.service_token import make_service_token
from app.config import Settings
from app.domain.worker import BookingWorker
from app.main import create_booking_app
from app.repository.base import RepositoryUnavailable
from app.repository.mysql import MySQLIdempotencyRepository
from app.repository.reservations_mysql import MySQLReservationRepository
from event_contracts import make_envelope, validate_envelope
from fastapi.testclient import TestClient
from platform_kit import OutboxRelay, ValidatingProducer
from test_e2e import HOST, PropertyService, db, event_for, make_property, token, wait_for
from test_e2e import SETTINGS as E2E_SETTINGS

GROUP = f"it-b2-worker-{uuid.uuid4().hex[:8]}"
GUEST_PREFIX = f"guest-b2-{uuid.uuid4().hex[:8]}"
TODAY = date.today()
CREATED: list[str] = []


@pytest.fixture(scope="module")
def stack():
    repo = MySQLReservationRepository(E2E_SETTINGS)
    try:
        repo.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable: {exc}")
    from confluent_kafka.admin import AdminClient

    try:
        topics = AdminClient({"bootstrap.servers": E2E_SETTINGS.kafka_bootstrap}).list_topics(timeout=4).topics
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Kafka not reachable: {exc}")
    for needed in ("booking.approved", "booking.declined"):
        if needed not in topics:
            pytest.skip(f"topic {needed} missing: run `make topics`")
    return repo


@pytest.fixture(scope="module")
def property_service(stack):
    service = PropertyService()
    try:
        service.start()
    except BaseException:
        service.stop()
        raise
    yield service
    service.stop()
    db("DELETE FROM reservations WHERE guest_id LIKE %s", (f"{GUEST_PREFIX}%",))
    db("DELETE FROM processed_events WHERE consumer_group = %s", (GROUP,))
    db("DELETE FROM api_idempotency WHERE actor_id = %s", (HOST,))
    for pid in CREATED:
        db("DELETE FROM outbox_events WHERE msg_key = %s", (pid,))


@pytest.fixture(scope="module")
def settings(property_service) -> Settings:
    return Settings(**{**E2E_SETTINGS.__dict__, "property_service_url": property_service.url})


def booking_api(repo, settings, **kwargs) -> TestClient:
    """The real booking API: real MySQL, the real property-service for lookups AND for RESERVE/RELEASE (default wiring)."""
    app = create_booking_app(MySQLIdempotencyRepository(settings), None, settings, repo, **kwargs)
    return TestClient(app, raise_server_exceptions=False)


def new_property(property_service) -> str:
    pid = make_property(property_service)
    CREATED.append(pid)
    return pid


def pending(repo, settings, pid: str, guest_no: int, start_offset: int, nights: int = 3) -> str:
    """One PENDING reservation through the real worker handler, asking the real property-service."""
    rid = f"reservation-{uuid.uuid4()}"
    start = TODAY + timedelta(days=start_offset)
    payload = {
        "reservation_id": rid,
        "property_id": pid,
        "guest_id": f"{GUEST_PREFIX}-{guest_no}",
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
        idempotency_key=f"booking-request-b2-{uuid.uuid4()}",
        trace_id=f"trace-{uuid.uuid4()}",
    )
    BookingWorker(repo, HttpPropertyDirectory(settings.property_service_url), GROUP).handle(env)
    assert status_of(rid) == "PENDING"
    return rid


def status_of(rid: str) -> str:
    return db("SELECT status FROM reservations WHERE reservation_id=%s", (rid,))[0]["status"]


def approve(client, rid: str, key: str | None = None):
    return client.post(
        "/bookings/approve",
        json={"reservation_id": rid},
        headers={**token(HOST, "host"), "Idempotency-Key": key or f"b2-{uuid.uuid4()}"},
    )


def ledger(property_service, pid: str, start: date, end: date) -> dict:
    """The real property-service's public view of the calendar over a window."""
    r = httpx.post(
        f"{property_service.url}/properties/availability",
        timeout=5,
        json={"action": "QUERY", "property_id": pid, "start_date": start.isoformat(), "end_date": end.isoformat()},
    )
    assert r.status_code == 200, r.text
    return r.json()["data"]


def relay(stack, settings) -> int:
    published = 0
    r = OutboxRelay(stack.connect, ValidatingProducer(settings.kafka_bootstrap, "booking-worker"), service="booking-worker")
    for _ in range(5):
        n = r.run_once()
        published += n
        if n == 0:
            break
    return published


def overlapping_confirmed_pairs(pid: str) -> int:
    return db(
        "SELECT COUNT(*) AS n FROM reservations a JOIN reservations b ON a.property_id = b.property_id "
        "AND a.reservation_id < b.reservation_id AND a.status = 'CONFIRMED' AND b.status = 'CONFIRMED' "
        "AND a.check_in < b.check_out AND b.check_in < a.check_out WHERE a.property_id = %s",
        (pid,),
    )[0]["n"]


# ---------------------------------------------------------------------------------------------------------------- tests
def test_approve_holds_the_nights_in_the_real_calendar_and_publishes_to_kafka(stack, settings, property_service):
    pid = new_property(property_service)
    rid = pending(stack, settings, pid, 1, 30)
    stay = (TODAY + timedelta(days=30), TODAY + timedelta(days=33))
    assert ledger(property_service, pid, *stay)["is_available"] is True  # free before

    r = approve(booking_api(stack, settings), rid)
    assert r.status_code == 200 and r.json()["data"]["status"] == "CONFIRMED"
    after = ledger(property_service, pid, *stay)  # the REAL ledger now holds the three nights
    assert after["is_available"] is False and len(after["conflicting_nights"]) == 3 and len(after["reserved"]) == 1
    assert (
        ledger(property_service, pid, stay[1], stay[1] + timedelta(days=2))["is_available"] is True
    )  # the day after is free

    assert relay(stack, settings) >= 1
    env, key, partition, offset = wait_for(lambda: event_for("booking.approved", rid), "booking.approved on Kafka")
    validate_envelope(env, "booking.approved")
    assert key == pid and env["payload"]["approved_by"] == HOST and env["payload"]["total"] == 3 * 120 + 25 + 36
    print(f"\nRAW KAFKA RECORD topic=booking.approved partition={partition} offset={offset} key={key}")
    print(json.dumps(env, indent=2))


def test_when_the_host_blocked_a_night_meanwhile_the_request_is_declined_by_the_real_ledger(
    stack, settings, property_service
):
    pid = new_property(property_service)
    rid = pending(stack, settings, pid, 1, 50)
    blocked = httpx.post(
        f"{property_service.url}/properties/availability",
        headers=token(HOST, "host"),
        timeout=5,
        json={
            "action": "BLOCK",
            "property_id": pid,
            "start_date": (TODAY + timedelta(days=51)).isoformat(),
            "end_date": (TODAY + timedelta(days=52)).isoformat(),
        },
    )
    assert blocked.status_code == 201, blocked.text  # the host blocks night 51 after the guest asked

    r = approve(booking_api(stack, settings), rid)
    assert r.status_code == 409 and r.json()["error"]["code"] == "DATES_UNAVAILABLE"
    assert r.json()["error"]["details"]["conflicting_nights"] == [(TODAY + timedelta(days=51)).isoformat()]
    assert status_of(rid) == "DECLINED"
    assert (
        ledger(property_service, pid, TODAY + timedelta(days=50), TODAY + timedelta(days=53))["reserved"] == []
    )  # nothing held
    relay(stack, settings)
    env, *_ = wait_for(lambda: event_for("booking.declined", rid), "booking.declined on Kafka")
    assert env["payload"]["reason_code"] == "DATES_NO_LONGER_AVAILABLE"


@pytest.mark.parametrize("shape", ["same nights", "sliding window"])
def test_ten_simultaneous_approvals_on_the_real_ledger_never_double_book(stack, settings, property_service, shape):
    """REQ-BOOK-05 / core challenge #1: ten hosts' clicks at once, the real calendar decides, three rounds."""
    for _ in range(3):
        pid = new_property(property_service)
        offsets = (
            [60] * 10 if shape == "same nights" else [60 + i for i in range(10)]
        )  # sliding: each overlaps its neighbours
        rids = [pending(stack, settings, pid, n, off) for n, off in enumerate(offsets)]
        answers, barrier = [], threading.Barrier(10)

        def click(rid, pid=pid, answers=answers, barrier=barrier):
            client = booking_api(stack, settings)  # its own app, like ten separate requests
            barrier.wait()
            answers.append(approve(client, rid).status_code)

        threads = [threading.Thread(target=click, args=(rid,)) for rid in rids]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)

        statuses = [status_of(r) for r in rids]
        assert set(answers) <= {200, 409}, answers  # nothing crashed, nothing timed out
        confirmed = [r for r, s in zip(rids, statuses, strict=True) if s == "CONFIRMED"]
        assert len(confirmed) == answers.count(200) >= 1
        assert overlapping_confirmed_pairs(pid) == 0  # the self-join finds no overlap
        if shape == "same nights":
            assert sorted(answers) == [200] + [409] * 9 and statuses.count("DECLINED") == 9
        # the REAL calendar holds exactly the confirmed stays and nothing else
        rows = {r: db("SELECT check_in, check_out FROM reservations WHERE reservation_id=%s", (r,))[0] for r in confirmed}
        held = ledger(property_service, pid, TODAY + timedelta(days=59), TODAY + timedelta(days=75))["reserved"]
        assert sorted((b["start_date"], b["end_date"]) for b in held) == sorted(
            (v["check_in"].isoformat(), v["check_out"].isoformat()) for v in rows.values()
        )


def test_property_service_down_gives_503_with_nothing_changed_then_a_retry_works(stack, settings, property_service):
    pid = new_property(property_service)
    rid = pending(stack, settings, pid, 1, 100)
    events_before = len(db("SELECT 1 FROM outbox_events WHERE msg_key=%s", (pid,)))
    property_service.stop()
    try:
        r = approve(booking_api(stack, settings), rid)
        assert r.status_code == 503 and r.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
        row = db("SELECT status, row_version FROM reservations WHERE reservation_id=%s", (rid,))[0]
        assert (row["status"], row["row_version"]) == ("PENDING", 1)
        assert len(db("SELECT 1 FROM outbox_events WHERE msg_key=%s", (pid,))) == events_before
    finally:
        property_service.start()
    assert approve(booking_api(stack, settings), rid).status_code == 200  # the host simply tries again


def test_a_hold_left_by_a_crashed_approval_is_picked_up_by_the_retry(stack, settings, property_service):
    """Crash after RESERVE, before the reservation commit: RESERVE is idempotent, so the retry just goes on."""
    pid = new_property(property_service)
    rid = pending(stack, settings, pid, 1, 120)
    HttpPropertyDirectory(
        settings.property_service_url, service_token=lambda: make_service_token(settings.jwt_secret)
    ).reserve(pid, rid, TODAY + timedelta(days=120), TODAY + timedelta(days=123))  # the first attempt got this far
    assert status_of(rid) == "PENDING"
    assert approve(booking_api(stack, settings), rid).status_code == 200 and status_of(rid) == "CONFIRMED"
    assert (
        len(ledger(property_service, pid, TODAY + timedelta(days=119), TODAY + timedelta(days=125))["reserved"]) == 1
    )  # not twice


def test_a_failed_commit_keeps_the_hold_in_the_real_calendar_and_the_retry_goes_through(stack, settings, property_service):
    pid = new_property(property_service)
    rid = pending(stack, settings, pid, 1, 140)
    window = (TODAY + timedelta(days=140), TODAY + timedelta(days=143))

    class FailingOnEvent:
        """The real repository, except the event write inside the approve transaction fails."""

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

    r = approve(booking_api(FailingOnEvent(stack), settings), rid)
    assert r.status_code == 500 and status_of(rid) == "PENDING"
    # The hold stays in the REAL calendar. (Releasing would be wrong: the real property-service refuses a second RESERVE
    # for a released reservation_id, so the host's retry could never succeed. RESERVE is idempotent, so the retry goes on.)
    assert ledger(property_service, pid, *window)["is_available"] is False
    retry = approve(booking_api(stack, settings), rid)
    assert retry.status_code == 200 and status_of(rid) == "CONFIRMED"
    assert len(ledger(property_service, pid, *window)["reserved"]) == 1  # one hold, not two


def test_decline_never_touches_the_calendar(stack, settings, property_service):
    pid = new_property(property_service)
    rid = pending(stack, settings, pid, 1, 160)
    client = booking_api(stack, settings)
    r = client.post(
        "/bookings/decline",
        json={"reservation_id": rid, "reason": "Closed that week"},
        headers={**token(HOST, "host"), "Idempotency-Key": f"b2-{uuid.uuid4()}"},
    )
    assert r.status_code == 200 and status_of(rid) == "DECLINED"
    assert ledger(property_service, pid, TODAY + timedelta(days=160), TODAY + timedelta(days=163))["is_available"] is True


def test_no_property_in_these_tests_ever_has_two_overlapping_confirmed_stays(stack, settings, property_service):
    """After everything above: on every property these tests created, no two CONFIRMED stays overlap (REQ-BOOK-05)."""
    assert CREATED, "the tests above create the properties"
    for pid in CREATED:
        assert overlapping_confirmed_pairs(pid) == 0
