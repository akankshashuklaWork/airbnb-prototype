"""Instant-book unit tests (BR-02): the worker confirms at once when the real calendar lets it hold the nights.

In-memory repository, a fake property directory and the fake availability ledger from test_actions (one row per
property-night). Run from the repo root:  .venv/bin/python -m pytest services/booking-service/tests/test_instant_book.py -q
"""

from __future__ import annotations

import threading
import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from app.domain.worker import BookingWorker, PropertyInfo
from app.repository.reservations_memory import InMemoryReservationRepository
from event_contracts import make_envelope, validate_envelope
from platform_kit import TransientError
from test_actions import FakeLedger
from test_worker import FakeDirectory

CHECK_IN = date.today() + timedelta(days=30)
CHECK_OUT = CHECK_IN + timedelta(days=3)
PROPERTY = "property-abc123"


def instant_property(**over) -> PropertyInfo:
    values = {"instant_book": True, "city": "San Jose"} | over
    return PropertyInfo(PROPERTY, "host-222", "ACTIVE", 4, Decimal("100"), Decimal("20"), **values)


def requested(guest_no: int = 1, **payload_over):
    rid = f"reservation-{uuid.uuid4()}"
    payload = {
        "reservation_id": rid,
        "property_id": PROPERTY,
        "guest_id": f"guest-{guest_no:08d}",
        "check_in": CHECK_IN.isoformat(),
        "check_out": CHECK_OUT.isoformat(),
        "guest_count": 2,
        **payload_over,
    }
    return make_envelope(
        "booking.requested",
        "reservation",
        rid,
        payload,
        actor_id=payload["guest_id"],
        idempotency_key=f"booking-request-{uuid.uuid4()}",
        trace_id=f"trace-{uuid.uuid4()}",
    )


@pytest.fixture
def repo():
    return InMemoryReservationRepository()


@pytest.fixture
def ledger():
    return FakeLedger()


@pytest.fixture
def directory():
    return FakeDirectory(instant_property())


@pytest.fixture
def worker(repo, directory, ledger):
    return BookingWorker(repo, directory, ledger=ledger)


def all_rows(repo):
    return list(repo.reservations.values())


# ------------------------------------------------------------------------------------------------------ the happy path
def test_an_instant_book_request_is_confirmed_at_once_and_holds_the_nights(worker, repo, ledger):
    env = requested()
    worker.handle(env)
    (res,) = all_rows(repo)
    assert res.status == "CONFIRMED" and res.reason == "INSTANT_BOOK" and res.host_id == "host-222"
    assert res.price_breakdown["total"] == 350.0
    assert all(ledger.held[(PROPERTY, n)] == res.reservation_id for n in FakeLedger.nights(CHECK_IN, CHECK_OUT))
    assert ledger.reserve_calls == 1
    ((topic, key, event),) = repo.outbox
    assert topic == "booking.approved" and key == PROPERTY
    validate_envelope(event, "booking.approved")
    assert event["trace_id"] == env["trace_id"] and event["idempotency_key"] == f"booking.approved-{res.reservation_id}"
    assert (event["payload"]["approved_by"], event["payload"]["instant_book"]) == ("system-instant-book", True)
    assert (event["payload"]["total"], event["payload"]["nights"], event["payload"]["city"]) == (350.0, 3, "San Jose")
    assert repo.history == [(res.reservation_id, None, "CONFIRMED", "INSTANT_BOOK")]


def test_when_the_nights_are_taken_the_request_is_rejected_and_nothing_is_held(worker, repo, ledger):
    ledger.block(PROPERTY, CHECK_IN + timedelta(days=1), CHECK_IN + timedelta(days=2))
    worker.handle(requested())
    (res,) = all_rows(repo)
    assert res.status == "REJECTED" and res.reason == "DATES_UNAVAILABLE"
    assert [t for t, _, _ in repo.outbox] == ["booking.rejected"]
    assert {v for v in ledger.held.values()} == {"host-block"}  # only the host's own block remains


def test_a_normal_listing_is_still_pending_and_never_reserves(repo, ledger):
    worker = BookingWorker(repo, FakeDirectory(instant_property(instant_book=False)), ledger=ledger)
    worker.handle(requested())
    assert all_rows(repo)[0].status == "PENDING" and ledger.reserve_calls == 0 and repo.outbox[0][0] == "booking.pending"


def test_without_a_ledger_an_instant_book_listing_falls_back_to_pending(repo, directory):
    BookingWorker(repo, directory).handle(requested())  # no ledger wired
    assert all_rows(repo)[0].status == "PENDING"


# --------------------------------------------------------------------------------------------- the first rules still apply
def test_a_duplicate_request_is_rejected_before_anything_is_held(worker, repo, ledger):
    worker.handle(requested(1))
    worker.handle(requested(1))  # the same guest asks again for the same nights under another key
    assert sorted(r.status for r in all_rows(repo)) == ["CONFIRMED", "REJECTED"]
    assert [r.reason for r in all_rows(repo) if r.status == "REJECTED"] == [
        "DUPLICATE_REQUEST"
    ] and ledger.reserve_calls == 1


def test_capacity_and_inactive_are_checked_before_holding(ledger):
    too_small = PropertyInfo(PROPERTY, "host-222", "ACTIVE", 1, Decimal("100"), Decimal("0"), True)
    inactive = PropertyInfo(PROPERTY, "host-222", "INACTIVE", 4, Decimal("100"), Decimal("0"), True)
    for prop, code in [(too_small, "CAPACITY_EXCEEDED"), (inactive, "PROPERTY_INACTIVE")]:
        repo = InMemoryReservationRepository()
        BookingWorker(repo, FakeDirectory(prop), ledger=ledger).handle(requested())
        assert all_rows(repo)[0].reason == code
    assert ledger.reserve_calls == 0


def test_an_ai_booking_still_needs_a_human_approval_even_for_instant_book(worker, repo, ledger):
    worker.handle(requested(ai_task_id="task-1"))
    assert all_rows(repo)[0].reason == "INVALID_AI_APPROVAL" and ledger.reserve_calls == 0


# ------------------------------------------------------------------------------------------------------ failures and retries
def test_property_service_down_is_a_transient_error_and_nothing_is_saved(worker, repo, ledger):
    ledger.down = True
    with pytest.raises(TransientError):
        worker.handle(requested())
    assert not repo.reservations and not repo.outbox and ledger.held == {}


def test_the_same_message_twice_reserves_and_saves_once(worker, repo, ledger):
    env = requested()
    worker.handle(env)
    worker.handle(env)  # Kafka delivers at least once
    assert len(repo.reservations) == 1 and len(repo.outbox) == 1


def test_if_saving_fails_after_the_hold_the_retry_goes_on_and_confirms(directory, ledger):
    """The documented crash row 'after RESERVE, before the reservation commit': the hold stays, the retry continues."""
    repo = InMemoryReservationRepository()
    real_save = repo.save_outcome
    calls = {"n": 0}

    def flaky_save(outcome, group):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("database failed after RESERVE")
        return real_save(outcome, group)

    repo.save_outcome = flaky_save
    worker, env = BookingWorker(repo, directory, ledger=ledger), requested()
    with pytest.raises(RuntimeError):
        worker.handle(env)
    assert not repo.reservations and len(ledger.held) == 3  # nothing saved, but the nights are held for this reservation
    worker.handle(env)  # the platform redelivers the same message
    (res,) = all_rows(repo)
    assert (
        res.status == "CONFIRMED" and ledger.reserve_calls == 2 and len(set(ledger.held.values())) == 1
    )  # one hold, not two


# ------------------------------------------------------------------------------------------------------ the race
def test_fifty_simultaneous_requests_confirm_exactly_one(repo, directory, ledger):
    """REQ-BOOK-05, instant-book form: 50 guests, the same nights, at the same moment, 50 handlers in parallel."""
    barrier, errors = threading.Barrier(50), []

    def go(n):
        try:
            barrier.wait()
            BookingWorker(repo, directory, ledger=ledger).handle(requested(n))
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=go, args=(n,)) for n in range(50)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    statuses = sorted(r.status for r in all_rows(repo))
    assert statuses == ["CONFIRMED"] + ["REJECTED"] * 49
    assert {r.reason for r in all_rows(repo) if r.status == "REJECTED"} == {"DATES_UNAVAILABLE"}
    winner = next(r for r in all_rows(repo) if r.status == "CONFIRMED")
    assert set(ledger.held.values()) == {winner.reservation_id}  # the calendar holds only the winner
    topics = sorted(t for t, _, _ in repo.outbox)
    assert topics == ["booking.approved"] + ["booking.rejected"] * 49
