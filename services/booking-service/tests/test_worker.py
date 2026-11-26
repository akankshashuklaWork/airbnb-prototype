"""US-19 part 2a unit tests: the booking-worker's decisions, with an in-memory repository and a fake property directory.

Run from the repo root:  .venv/bin/python -m pytest services/booking-service/tests/test_worker.py -q
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from app.domain.pricing import price_breakdown
from app.domain.worker import BookingWorker, PropertyInfo
from app.repository.reservations_memory import InMemoryReservationRepository
from event_contracts import make_envelope, validate_envelope
from platform_kit import PermanentError, TransientError

CHECK_IN = date.today() + timedelta(days=30)
CHECK_OUT = CHECK_IN + timedelta(days=3)
PROPERTY = "property-abc123"
GUEST = "guest-11111111-1111-4111-8111-111111111111"


class FakeDirectory:
    def __init__(self, prop: PropertyInfo | None = None, available: bool = True) -> None:
        self.prop = (
            prop if prop is not None else PropertyInfo(PROPERTY, "host-222", "ACTIVE", 4, Decimal("100"), Decimal("20"))
        )
        self.available = available
        self.down = False
        self.calls = 0

    def get_property(self, property_id):
        self.calls += 1
        if self.down:
            raise TransientError("property-service unreachable")
        return self.prop

    def dates_available(self, property_id, check_in, check_out):
        if self.down:
            raise TransientError("property-service unreachable")
        return self.available


def requested(**payload_over):
    rid = f"reservation-{uuid.uuid4()}"
    payload = {
        "reservation_id": rid,
        "property_id": PROPERTY,
        "guest_id": GUEST,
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
        actor_id=GUEST,
        idempotency_key=f"booking-request-{uuid.uuid4()}",
        trace_id=f"trace-{uuid.uuid4()}",
    )


@pytest.fixture
def repo():
    return InMemoryReservationRepository()


@pytest.fixture
def directory():
    return FakeDirectory()


@pytest.fixture
def worker(repo, directory):
    return BookingWorker(repo, directory)


def only(repo):
    assert len(repo.reservations) == 1 and len(repo.outbox) == 1 and len(repo.history) == 1  # one of each, always
    return next(iter(repo.reservations.values())), repo.outbox[0]


# ------------------------------------------------------------------------------------------------ the happy path
def test_a_valid_request_becomes_a_pending_reservation_with_a_valid_event(worker, repo):
    env = requested(guest_message="Late arrival")
    worker.handle(env)
    res, (topic, key, event) = only(repo)
    assert res.status == "PENDING" and res.reason is None and res.host_id == "host-222"
    assert res.guest_message == "Late arrival" and res.idempotency_key == env["idempotency_key"]
    assert topic == "booking.pending" and key == PROPERTY  # keyed by property_id, like the request
    validate_envelope(event, "booking.pending")  # the real contract
    assert event["trace_id"] == env["trace_id"]  # one trace from request to result
    assert event["idempotency_key"] == f"booking.pending-{res.reservation_id}"
    assert event["payload"]["status"] == "PENDING" and event["payload"]["host_id"] == "host-222"
    assert repo.history == [(res.reservation_id, None, "PENDING", None)]


def test_the_price_comes_from_the_property_not_the_client(worker, repo):
    worker.handle(requested())  # 3 nights x 100 + 20 cleaning + 10% service fee
    res, _ = only(repo)
    assert res.price_breakdown == {
        "nights": 3,
        "nightly_price": 100.0,
        "subtotal": 300.0,
        "cleaning_fee": 20.0,
        "service_fee": 30.0,
        "total": 350.0,
        "currency": "USD",
    }


# ------------------------------------------------------------------------------------------------ rejections
@pytest.mark.parametrize(
    "setup,code",
    [
        (lambda d, r: setattr(d, "prop", None), "PROPERTY_NOT_FOUND"),
        (
            lambda d, r: setattr(d, "prop", PropertyInfo(PROPERTY, "host-222", "INACTIVE", 4, Decimal("100"), Decimal("0"))),
            "PROPERTY_INACTIVE",
        ),
        (
            lambda d, r: setattr(d, "prop", PropertyInfo(PROPERTY, "host-222", "ACTIVE", 1, Decimal("100"), Decimal("0"))),
            "CAPACITY_EXCEEDED",
        ),
        (lambda d, r: setattr(d, "available", False), "DATES_UNAVAILABLE"),
    ],
)
def test_business_rejections_are_saved_and_published_with_a_reason_code(worker, repo, directory, setup, code):
    setup(directory, repo)
    worker.handle(requested())
    res, (topic, key, event) = only(repo)
    assert res.status == "REJECTED" and res.reason == code
    assert topic == "booking.rejected" and event["payload"]["reason_code"] == code
    validate_envelope(event, "booking.rejected")
    assert repo.history == [(res.reservation_id, None, "REJECTED", code)]


def test_a_second_request_for_overlapping_dates_under_another_key_is_a_duplicate(worker, repo):
    worker.handle(requested())
    worker.handle(requested())  # same guest, same property, same dates, a different Idempotency-Key
    statuses = sorted(r.status for r in repo.reservations.values())
    assert statuses == ["PENDING", "REJECTED"]
    assert [r.reason for r in repo.reservations.values() if r.status == "REJECTED"] == ["DUPLICATE_REQUEST"]


def test_ai_bookings_need_a_human_approval(worker, repo):
    worker.handle(requested(ai_task_id="task-1"))
    res, _ = only(repo)
    assert res.status == "REJECTED" and res.reason == "INVALID_AI_APPROVAL"


def test_an_approved_ai_booking_proceeds(worker, repo):
    repo.approvals.add(("task-1", PROPERTY))
    worker.handle(requested(ai_task_id="task-1"))
    assert next(iter(repo.reservations.values())).status == "PENDING"


def test_an_approval_for_a_different_property_does_not_count(worker, repo):
    repo.approvals.add(("task-1", "property-other"))
    worker.handle(requested(ai_task_id="task-1"))
    assert next(iter(repo.reservations.values())).reason == "INVALID_AI_APPROVAL"


# ------------------------------------------------------------------------------------------------ idempotency and failures
def test_the_same_message_twice_makes_one_reservation_and_one_event(worker, repo):
    env = requested()
    worker.handle(env)
    worker.handle(env)  # Kafka delivers at least once
    assert len(repo.reservations) == 1 and len(repo.outbox) == 1 and len(repo.history) == 1


def test_an_outage_raises_a_transient_error_and_saves_nothing(worker, repo, directory):
    directory.down = True
    with pytest.raises(TransientError):  # the platform retries three times, then dead-letters it
        worker.handle(requested())
    assert not repo.reservations and not repo.outbox and not repo.history


@pytest.mark.parametrize(
    "over",
    [
        {"check_in": "not-a-date"},
        {"check_out": CHECK_IN.isoformat()},
        {"check_out": (CHECK_IN + timedelta(days=31)).isoformat()},
    ],
)
def test_unreadable_or_impossible_stays_are_permanent_errors(worker, repo, over):
    with pytest.raises(PermanentError):  # retrying cannot help: straight to the dead-letter topic
        worker.handle(requested(**over))
    assert not repo.reservations


# ------------------------------------------------------------------------------------------------ pricing (BR-04)
def _oracle(nights: int, nightly_cents: int, cleaning_cents: int) -> tuple[int, int, int]:
    """Independent check in whole cents: 10% of a cent amount, rounded half up, is (x + 5) // 10."""
    subtotal = nights * nightly_cents
    fee = (subtotal + 5) // 10
    return subtotal, fee, subtotal + cleaning_cents + fee


CASES = [
    (n, p, c)
    for n, p, c in [
        (1, "100", "0"),
        (2, "99.99", "15"),
        (3, "149.95", "20"),
        (7, "89.50", "35.50"),
        (30, "1", "0"),
        (30, "10000", "2000"),
        (4, "0.05", "0"),
        (5, "12.34", "1.01"),
        (6, "250.25", "0"),
        (10, "75.75", "40"),
        (1, "1", "0.01"),
        (2, "33.33", "7.77"),
        (3, "199.99", "49.99"),
        (9, "61.15", "0"),
        (14, "120.05", "25"),
        (21, "45.45", "10"),
        (28, "320.10", "80"),
        (13, "17.05", "3.33"),
        (8, "999.99", "100"),
        (11, "5.55", "5.55"),
    ]
]


@pytest.mark.parametrize("nights,nightly,cleaning", CASES)
def test_price_matches_an_independent_calculation_in_cents(nights, nightly, cleaning):
    got = price_breakdown(nights, Decimal(nightly), Decimal(cleaning))
    subtotal, fee, total = _oracle(nights, round(Decimal(nightly) * 100), round(Decimal(cleaning) * 100))
    assert round(got["subtotal"] * 100) == subtotal
    assert round(got["service_fee"] * 100) == fee
    assert round(got["total"] * 100) == total
    assert got["nights"] == nights and got["currency"] == "USD"
