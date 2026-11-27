"""US-20 part C: cancel END-TO-END against the REAL property-service ledger, real MySQL and real Kafka.

    guest or host -> POST /bookings/cancel -> booking_db transaction -> RELEASE over HTTP (real property-service)
                  -> outbox relay -> Kafka booking.cancelled

Skipped when MySQL or Kafka is not reachable. Needs `make up && make topics`. Run from the repo root:
    .venv/bin/python -m pytest services/booking-service/tests/test_cancel_e2e.py -v -s
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import timedelta

import pytest
from app.config import Settings
from app.repository.base import RepositoryUnavailable
from app.repository.reservations_mysql import MySQLReservationRepository
from event_contracts import validate_envelope
from test_approve_e2e import (
    CREATED,
    GUEST_PREFIX,
    HOST,
    TODAY,
    approve,
    booking_api,
    ledger,
    new_property,
    pending,
    relay,
    status_of,
)
from test_e2e import SETTINGS as E2E_SETTINGS
from test_e2e import PropertyService, db, event_for, token, wait_for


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
    if "booking.cancelled" not in topics:
        pytest.skip("topic booking.cancelled missing: run `make topics`")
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
    db("DELETE FROM api_idempotency WHERE actor_id = %s OR actor_id LIKE %s", (HOST, f"{GUEST_PREFIX}%"))
    for pid in CREATED:
        db("DELETE FROM outbox_events WHERE msg_key = %s", (pid,))


@pytest.fixture(scope="module")
def settings(property_service) -> Settings:
    return Settings(**{**E2E_SETTINGS.__dict__, "property_service_url": property_service.url})


def guest_of(n: int) -> tuple[str, str]:
    return f"{GUEST_PREFIX}-{n}", "guest"


def cancel(client, rid, who, reason=None, key=None):
    body = {"reservation_id": rid} | ({"reason": reason} if reason is not None else {})
    return client.post(
        "/bookings/cancel", json=body, headers={**token(*who), "Idempotency-Key": key or f"b2-{uuid.uuid4()}"}
    )


def window(offset: int, nights: int = 3):
    return TODAY + timedelta(days=offset), TODAY + timedelta(days=offset + nights)


# ---------------------------------------------------------------------------------------------------------------- tests
def test_cancelling_a_confirmed_stay_frees_the_nights_in_the_real_calendar_and_publishes_to_kafka(
    stack, settings, property_service
):
    pid = new_property(property_service)
    first = pending(stack, settings, pid, 1, 30)
    assert approve(booking_api(stack, settings), first).status_code == 200
    assert ledger(property_service, pid, *window(30))["is_available"] is False  # held by the confirmed stay

    r = cancel(booking_api(stack, settings), first, guest_of(1), reason="Plans changed")  # 30 days ahead: well outside 48 h
    assert r.status_code == 200 and r.json()["data"]["status"] == "CANCELLED"
    after = ledger(property_service, pid, *window(30))
    assert after["is_available"] is True and after["reserved"] == []  # the REAL ledger let go of the nights

    second = pending(stack, settings, pid, 2, 30)  # another guest asks for exactly those nights
    assert approve(booking_api(stack, settings), second).status_code == 200  # and can now have them
    assert status_of(second) == "CONFIRMED"

    relay(stack, settings)
    env, key, partition, offset = wait_for(lambda: event_for("booking.cancelled", first), "booking.cancelled on Kafka")
    validate_envelope(env, "booking.cancelled")
    assert env["payload"]["previous_status"] == "CONFIRMED" and env["payload"]["nights_released"] is True
    print(f"\nRAW KAFKA RECORD topic=booking.cancelled partition={partition} offset={offset} key={key}")
    print(json.dumps(env, indent=2))


def test_inside_the_window_the_guest_is_refused_and_the_host_may_still_cancel(stack, settings, property_service):
    pid = new_property(property_service)
    rid = pending(stack, settings, pid, 1, 1)  # the stay starts tomorrow: far inside 48 hours
    assert approve(booking_api(stack, settings), rid).status_code == 200

    refused = cancel(booking_api(stack, settings), rid, guest_of(1))
    assert refused.status_code == 422 and refused.json()["error"]["code"] == "CANCELLATION_WINDOW_CLOSED"
    assert refused.json()["error"]["details"]["window_hours"] == 48 and refused.json()["error"]["details"]["hours_left"] < 48
    assert status_of(rid) == "CONFIRMED" and ledger(property_service, pid, *window(1))["is_available"] is False

    no_reason = cancel(booking_api(stack, settings), rid, (HOST, "host"))
    assert no_reason.status_code == 422 and no_reason.json()["error"]["code"] == "REASON_REQUIRED"
    host = cancel(booking_api(stack, settings), rid, (HOST, "host"), reason="Burst pipe")
    assert host.status_code == 200 and host.json()["data"]["cancelled_by"] == "host"
    assert ledger(property_service, pid, *window(1))["is_available"] is True


def test_property_service_down_cancels_anyway_and_the_same_request_finishes_the_release(stack, settings, property_service):
    pid = new_property(property_service)
    rid = pending(stack, settings, pid, 1, 40)
    assert approve(booking_api(stack, settings), rid).status_code == 200
    key = f"b2-{uuid.uuid4()}"
    property_service.stop()
    try:
        first = cancel(booking_api(stack, settings), rid, guest_of(1), key=key)
        assert first.status_code == 503 and first.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
        assert status_of(rid) == "CANCELLED"  # the cancellation itself is recorded
    finally:
        property_service.start()
    assert ledger(property_service, pid, *window(40))["is_available"] is False  # but the nights are still held

    second = cancel(booking_api(stack, settings), rid, guest_of(1), key=key)  # the SAME request, repeated
    assert second.status_code == 200 and second.json()["data"]["status"] == "CANCELLED"
    assert ledger(property_service, pid, *window(40))["is_available"] is True
    assert (
        len(db("SELECT 1 FROM outbox_events WHERE msg_key=%s AND topic='booking.cancelled'", (pid,))) == 1
    )  # not cancelled twice


def test_cancelling_a_pending_request_works_whether_or_not_it_holds_nights(stack, settings, property_service):
    pid = new_property(property_service)
    never_reserved = pending(stack, settings, pid, 1, 50)
    r = cancel(booking_api(stack, settings), never_reserved, guest_of(1))  # the real RELEASE answers 404: nothing to free
    assert r.status_code == 200 and status_of(never_reserved) == "CANCELLED"

    # a failed approve commit leaves a hold on purpose (part B2); cancelling the PENDING request must clean it up
    holding = pending(stack, settings, pid, 2, 60)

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

    assert approve(booking_api(FailOnEvent(stack), settings), holding).status_code == 500
    assert ledger(property_service, pid, *window(60))["is_available"] is False  # the hold is there
    assert cancel(booking_api(stack, settings), holding, guest_of(2)).status_code == 200
    assert ledger(property_service, pid, *window(60))["is_available"] is True  # and now it is gone


def test_a_guest_cancelling_while_the_host_approves_always_leaves_the_calendar_consistent(stack, settings, property_service):
    """20 rounds of the race; whatever order wins, the booking database and the REAL calendar must tell the same story.

    In practice cancel wins every round (approve answers 409): approve makes an HTTP call before its transaction, while
    cancelling a PENDING request is one quick transaction. So this random race does not reach the other interleavings;
    the last test in this file forces the dangerous one (a cancel that lands between RESERVE and the commit).
    """
    outcomes = {"CONFIRMED": 0, "CANCELLED": 0}
    pairs: dict[tuple[int, int], int] = {}  # (approve answer, cancel answer) -> how many rounds
    for round_no in range(20):
        pid = new_property(property_service)
        rid = pending(stack, settings, pid, round_no, 70)
        answers, barrier = {}, threading.Barrier(2)

        def do(name, action, pid=pid, answers=answers, barrier=barrier):
            client = booking_api(stack, settings)
            barrier.wait()
            answers[name] = action(client).status_code

        threads = [
            threading.Thread(target=do, args=("approve", lambda c, rid=rid: approve(c, rid))),
            threading.Thread(target=do, args=("cancel", lambda c, rid=rid, n=round_no: cancel(c, rid, guest_of(n)))),
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)
        status = status_of(rid)
        assert set(answers.values()) <= {200, 409}, answers
        free = ledger(property_service, pid, *window(70))["is_available"]
        assert (status == "CONFIRMED") == (not free), (round_no, status, free, answers)  # held exactly when confirmed
        assert status in outcomes, status
        outcomes[status] += 1
        pairs[(answers["approve"], answers["cancel"])] = pairs.get((answers["approve"], answers["cancel"]), 0) + 1
    print(f"\n20 rounds of approve vs cancel: final states {outcomes}; (approve, cancel) answers {pairs}")
    assert sum(outcomes.values()) == 20


def test_a_cancellation_between_reserve_and_commit_frees_the_real_nights(stack, settings, property_service):
    """Forced order: approve's RESERVE succeeds on the real ledger, the guest's cancel commits, then approve commits."""
    from app.clients.property_client import HttpPropertyDirectory
    from app.clients.service_token import make_service_token

    pid = new_property(property_service)
    rid = pending(stack, settings, pid, 1, 80)
    real = HttpPropertyDirectory(
        settings.property_service_url, service_token=lambda: make_service_token(settings.jwt_secret)
    )
    cancelled = {}

    class CancelAfterReserve:
        def reserve(self, property_id, reservation_id, check_in, check_out):
            real.reserve(property_id, reservation_id, check_in, check_out)  # the nights are really held now
            assert ledger(property_service, pid, *window(80))["is_available"] is False
            cancelled["answer"] = cancel(
                booking_api(stack, settings), rid, guest_of(1)
            ).status_code  # the guest cancels right now

        def release(self, property_id, reservation_id):
            real.release(property_id, reservation_id)

    r = approve(booking_api(stack, settings, ledger=CancelAfterReserve()), rid)
    assert cancelled["answer"] == 200
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"  # approve finds it cancelled
    assert status_of(rid) == "CANCELLED"
    assert ledger(property_service, pid, *window(80))["is_available"] is True  # nothing is left held for a dead reservation
