"""US-20 part C unit tests: POST /bookings/cancel (BR-03), plus the release rules around decline.

In-memory repository and the fake availability ledger from test_actions; the clock is injected, so "47 hours before
check-in" is exact. Run from the repo root:  .venv/bin/python -m pytest services/booking-service/tests/test_cancel.py -q
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from app.domain import policy
from app.main import create_booking_app
from app.repository.memory import InMemoryIdempotencyRepository
from app.repository.reservations_memory import InMemoryReservationRepository
from event_contracts import validate_envelope
from fastapi.testclient import TestClient
from test_actions import (
    HOST,
    OTHER_HOST,
    PROPERTY,
    SETTINGS,
    FakeDirectory,
    FakeLedger,
    add,
    events,
    token,
)

CHECK_IN = date(2027, 3, 10)
CHECK_OUT = date(2027, 3, 13)  # nights 10, 11, 12
START = datetime(2027, 3, 10, tzinfo=UTC)  # check-in is measured to the start of this day


class Clock:
    def __init__(self, hours_before: float) -> None:
        self.hours_before = hours_before

    def __call__(self) -> datetime:
        return START - timedelta(hours=self.hours_before)


@pytest.fixture
def repo():
    return InMemoryReservationRepository()


@pytest.fixture
def ledger():
    return FakeLedger()


@pytest.fixture
def clock():
    return Clock(hours_before=100)  # far enough ahead unless a test says otherwise


@pytest.fixture
def idem():
    return InMemoryIdempotencyRepository()


@pytest.fixture
def client(repo, ledger, clock, idem):
    app = create_booking_app(idem, None, SETTINGS, repo, FakeDirectory(), ledger, clock)
    return TestClient(app, raise_server_exceptions=False)


def stay(repo, n: int = 1, status: str = "CONFIRMED", **over) -> str:
    rid = add(repo, n, status=status, check_in=CHECK_IN, check_out=CHECK_OUT, **over)
    return rid


def hold(ledger: FakeLedger, rid: str) -> None:
    for night in FakeLedger.nights(CHECK_IN, CHECK_OUT):
        ledger.held[(PROPERTY, night)] = rid


def cancel(client, rid, who=(f"guest-{1:04d}", "guest"), reason=None, key="auto"):
    headers = token(*who) if who else {}
    if key == "auto":
        key = f"it-{uuid.uuid4()}"
    if key:
        headers["Idempotency-Key"] = key
    body = {"reservation_id": rid} | ({"reason": reason} if reason is not None else {})
    return client.post("/bookings/cancel", json=body, headers=headers)


GUEST_1 = (f"guest-{1:04d}", "guest")  # the guest that add(repo, 1) creates
HOST_ = (HOST, "host")


# ------------------------------------------------------------------------------------------------------ the guest
def test_a_guest_can_cancel_a_pending_request_at_any_time(client, repo, clock):
    rid = stay(repo, 1, "PENDING")
    clock.hours_before = 1  # one hour before check-in: still fine for a PENDING one
    r = cancel(client, rid, GUEST_1)
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["status"] == "CANCELLED" and data["cancelled_by"] == "guest" and data["row_version"] == 2
    (event,) = events(repo, "booking.cancelled")
    validate_envelope(event, "booking.cancelled")
    assert (event["payload"]["previous_status"], event["payload"]["cancelled_by"], event["payload"]["nights_released"]) == (
        "PENDING",
        "guest",
        False,
    )
    assert event["idempotency_key"] == f"booking.cancelled-{rid}-PENDING" and event["trace_id"] == "trace-reservation-0001"


def test_a_guest_can_cancel_a_confirmed_stay_outside_the_window_and_the_nights_are_freed(client, repo, ledger, clock):
    rid = stay(repo, 1)
    hold(ledger, rid)
    clock.hours_before = 49
    r = cancel(client, rid, GUEST_1, reason="Plans changed")
    assert r.status_code == 200 and r.json()["data"]["status"] == "CANCELLED"
    assert r.json()["data"]["cancellation_reason"] == "Plans changed"
    assert ledger.held == {} and ledger.release_calls == [rid]  # the nights are free again
    (event,) = events(repo, "booking.cancelled")
    assert event["payload"]["previous_status"] == "CONFIRMED" and event["payload"]["nights_released"] is True
    assert event["payload"]["cancellation_reason"] == "Plans changed"
    assert event["idempotency_key"] == f"booking.cancelled-{rid}-CONFIRMED"
    assert [(h["from_status"], h["to_status"], h["changed_by"]) for h in r.json()["data"]["history"]][-1] == (
        "CONFIRMED",
        "CANCELLED",
        GUEST_1[0],
    )


def test_a_guest_cannot_cancel_a_confirmed_stay_inside_the_window(client, repo, ledger, clock):
    rid = stay(repo, 1)
    hold(ledger, rid)
    clock.hours_before = 47
    r = cancel(client, rid, GUEST_1)
    assert r.status_code == 422 and r.json()["error"]["code"] == "CANCELLATION_WINDOW_CLOSED"
    assert r.json()["error"]["details"] == {"window_hours": 48, "hours_left": 47.0}
    assert repo.rows[rid]["status"] == "CONFIRMED" and not repo.outbox and set(ledger.held.values()) == {rid}


def test_exactly_at_the_window_edge_is_still_allowed(client, repo, ledger, clock):
    rid = stay(repo, 1)
    hold(ledger, rid)
    clock.hours_before = 48
    assert cancel(client, rid, GUEST_1).status_code == 200


def test_changing_the_one_constant_changes_the_rule_with_no_other_edit(client, repo, ledger, clock, monkeypatch):
    """REQ-BOOK-09, the live-change drill: the window lives in policy.CANCELLATION_WINDOW_HOURS and nowhere else."""
    a, b = stay(repo, 1), stay(repo, 2, guest_id=f"guest-{2:04d}")
    hold(ledger, a)
    clock.hours_before = 47
    assert cancel(client, a, GUEST_1).status_code == 422  # 47 h is inside the 48 h window
    monkeypatch.setattr(policy, "CANCELLATION_WINDOW_HOURS", 24)
    assert cancel(client, a, GUEST_1).status_code == 200  # the same moment, now outside a 24 h window
    clock.hours_before = 49
    monkeypatch.setattr(policy, "CANCELLATION_WINDOW_HOURS", 72)
    assert cancel(client, b, (f"guest-{2:04d}", "guest")).status_code == 422  # 49 h is now inside a 72 h window


# ------------------------------------------------------------------------------------------------------ the host
def test_a_host_cancels_a_confirmed_stay_at_any_time_with_a_reason(client, repo, ledger, clock):
    rid = stay(repo, 1)
    hold(ledger, rid)
    clock.hours_before = 1  # the guest could not cancel now; the host can
    r = cancel(client, rid, HOST_, reason="Pipe burst")
    assert r.status_code == 200 and r.json()["data"]["cancelled_by"] == "host"
    assert r.json()["data"]["cancellation_reason"] == "Pipe burst" and ledger.held == {}
    (event,) = events(repo, "booking.cancelled")
    assert (event["payload"]["cancelled_by"], event["payload"]["cancellation_reason"]) == ("host", "Pipe burst")


@pytest.mark.parametrize("reason", [None, "", "   "])
def test_a_host_must_give_a_reason(client, repo, ledger, reason):
    rid = stay(repo, 1)
    hold(ledger, rid)
    r = cancel(client, rid, HOST_, reason=reason)
    assert r.status_code == 422 and r.json()["error"]["code"] == "REASON_REQUIRED"
    assert repo.rows[rid]["status"] == "CONFIRMED" and not repo.outbox and set(ledger.held.values()) == {rid}


def test_a_host_does_not_cancel_a_pending_request_they_decline_it(client, repo):
    rid = stay(repo, 1, "PENDING")
    r = cancel(client, rid, HOST_, reason="No")
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"
    assert repo.rows[rid]["status"] == "PENDING"


# ------------------------------------------------------------------------------------------------------ who and when
@pytest.mark.parametrize(
    "who,status,code",
    [
        ((f"guest-{9:04d}", "guest"), 403, "NOT_OWNER"),
        ((OTHER_HOST, "host"), 403, "NOT_OWNER"),
        (None, 401, None),
        ((HOST, "guest"), 403, "NOT_OWNER"),
        ((f"guest-{1:04d}", "host"), 403, "NOT_OWNER"),
        (("svc-x", "service"), 403, "FORBIDDEN"),
    ],
)
def test_only_the_guest_or_the_owning_host_may_cancel(client, repo, who, status, code):
    rid = stay(repo, 1, "PENDING")
    r = cancel(client, rid, who, reason="x")
    assert r.status_code == status and (code is None or r.json()["error"]["code"] == code)
    assert repo.rows[rid]["status"] == "PENDING"


def test_unknown_reservation_is_404(client):
    r = cancel(client, "reservation-nope", GUEST_1)
    assert r.status_code == 404 and r.json()["error"]["code"] == "RESERVATION_NOT_FOUND"


@pytest.mark.parametrize("status", ["DECLINED", "REJECTED", "CANCELLED", "EXPIRED"])
def test_only_pending_or_confirmed_can_be_cancelled(client, repo, status):
    rid = stay(repo, 1, status)
    r = cancel(client, rid, GUEST_1)
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"
    assert r.json()["error"]["details"]["current_status"] == status


def test_if_it_was_approved_while_the_guest_was_cancelling_the_guest_gets_a_409(client, repo):
    rid = stay(repo, 1, "PENDING")
    real_get = repo.get_reservation
    seen_stale = {"done": False}

    def stale_once(reservation_id):  # the check sees PENDING, then the host approves before our transaction runs
        row = real_get(reservation_id)
        if not seen_stale["done"] and row:
            seen_stale["done"] = True
            repo.rows[reservation_id]["status"] = "CONFIRMED"
            return {**row, "status": "PENDING"}
        return row

    repo.get_reservation = stale_once
    r = cancel(client, rid, GUEST_1)
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"
    assert repo.rows[rid]["status"] == "CONFIRMED" and not repo.outbox  # nothing was cancelled


# ------------------------------------------------------------------------------------------------------ idempotency
def test_the_same_key_replays_and_a_new_key_is_a_409(client, repo, ledger):
    rid = stay(repo, 1)
    hold(ledger, rid)
    key = f"it-{uuid.uuid4()}"
    first, again = cancel(client, rid, GUEST_1, key=key), cancel(client, rid, GUEST_1, key=key)
    assert first.status_code == again.status_code == 200 and first.json()["data"] == again.json()["data"]
    assert len(events(repo, "booking.cancelled")) == 1 and ledger.release_calls == [rid]
    assert cancel(client, rid, GUEST_1).status_code == 409  # a new key: a second cancellation, which is invalid


def test_the_same_key_for_a_different_request_is_409(client, repo):
    a, b = stay(repo, 1, "PENDING"), stay(repo, 2, "PENDING", guest_id=GUEST_1[0])  # two reservations, one guest
    key = f"it-{uuid.uuid4()}"
    cancel(client, a, GUEST_1, key=key)
    r = cancel(client, b, GUEST_1, key=key)
    assert r.status_code == 409 and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"


@pytest.mark.parametrize("key", [None, "short", "has spaces in it!"])
def test_a_missing_or_malformed_idempotency_key_is_422(client, repo, key):
    rid = stay(repo, 1, "PENDING")
    assert cancel(client, rid, GUEST_1, key=key).status_code == 422 and repo.rows[rid]["status"] == "PENDING"


# ------------------------------------------------------------------------------------------------------ freeing the nights
def test_if_freeing_the_nights_fails_the_same_request_finishes_the_job_without_cancelling_twice(client, repo, ledger):
    rid = stay(repo, 1)
    hold(ledger, rid)
    key = f"it-{uuid.uuid4()}"
    ledger.down = True
    first = cancel(client, rid, GUEST_1, key=key)
    assert first.status_code == 503 and first.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
    assert repo.rows[rid]["status"] == "CANCELLED" and len(events(repo, "booking.cancelled")) == 1  # the cancellation stands
    assert set(ledger.held.values()) == {rid}  # but the nights are still held

    ledger.down = False
    second = cancel(client, rid, GUEST_1, key=key)  # the SAME request, repeated
    assert second.status_code == 200 and second.json()["data"]["status"] == "CANCELLED"
    assert ledger.held == {} and len(events(repo, "booking.cancelled")) == 1 and repo.rows[rid]["row_version"] == 2
    assert cancel(client, rid, GUEST_1, key=key).json()["data"] == second.json()["data"]  # and now it simply replays


def test_a_cancelled_stay_frees_its_dates_for_the_next_guest(client, repo, ledger):
    """After the cancellation another request for the same nights can be approved, which needs the nights really free."""
    rid = stay(repo, 1)
    other = stay(repo, 2, "PENDING", guest_id=f"guest-{2:04d}")
    hold(ledger, rid)

    def approve(reservation_id):
        return client.post(
            "/bookings/approve",
            json={"reservation_id": reservation_id},
            headers={**token(*HOST_), "Idempotency-Key": f"it-{uuid.uuid4()}"},
        )

    assert approve(other).status_code == 409  # the nights are held by the confirmed stay
    stay_again = stay(repo, 3, "PENDING", guest_id=f"guest-{3:04d}")
    assert cancel(client, rid, GUEST_1, reason="x").status_code == 200
    assert approve(stay_again).status_code == 200 and repo.rows[stay_again]["status"] == "CONFIRMED"


def test_cancelling_a_pending_request_frees_a_hold_a_failed_approve_left_behind(client, repo, ledger):
    rid = stay(repo, 1, "PENDING")
    hold(ledger, rid)  # a failed approve commit keeps the hold on purpose; cancelling must clean it up
    assert cancel(client, rid, GUEST_1).status_code == 200
    assert ledger.held == {}


def test_declining_a_pending_request_frees_a_hold_a_failed_approve_left_behind(client, repo, ledger):
    rid = stay(repo, 1, "PENDING")
    hold(ledger, rid)
    r = client.post(
        "/bookings/decline", json={"reservation_id": rid}, headers={**token(*HOST_), "Idempotency-Key": f"it-{uuid.uuid4()}"}
    )
    assert r.status_code == 200 and ledger.held == {}


def test_the_cancel_route_is_in_the_api_spec(client):
    from api_contract.conformance import compare_routes, load_endpoints

    missing, extra = compare_routes(client.app, load_endpoints("booking-service"))
    assert extra == [] and ("POST", "/bookings/cancel") not in missing
