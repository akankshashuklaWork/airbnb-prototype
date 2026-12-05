"""US-20 part A unit tests: POST /bookings/get, /bookings/byGuest, /bookings/byProperty (in-memory repository, fake property
directory, no database or Kafka).

Run from the repo root:  .venv/bin/python -m pytest services/booking-service/tests/test_reads.py -q
"""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import jwt
import pytest
from api_contract import ApiError, ErrorCode
from api_contract.conformance import compare_routes, load_endpoints
from app.config import Settings
from app.domain.worker import PropertyInfo
from app.main import create_booking_app
from app.repository.memory import InMemoryIdempotencyRepository
from app.repository.reservations_memory import InMemoryReservationRepository
from fastapi.testclient import TestClient
from platform_kit import TransientError

SETTINGS = Settings(jwt_secret="unit-test-secret-0123456789-abcdefghij")
GUEST = "guest-11111111-1111-4111-8111-111111111111"
OTHER_GUEST = "guest-22222222-2222-4222-8222-222222222222"
HOST = "host-33333333-3333-4333-8333-333333333333"
OTHER_HOST = "host-44444444-4444-4444-8444-444444444444"
PROPERTY = "property-abc123"
TODAY = datetime.now(UTC).date()


class FakeDirectory:
    def __init__(self) -> None:
        self.down = False

    def get_property(self, property_id):
        if self.down:
            raise TransientError("property-service unreachable")
        if property_id != PROPERTY:
            return None
        return PropertyInfo(PROPERTY, HOST, "ACTIVE", 4, Decimal("100"), Decimal("20"))

    def dates_available(self, *_):
        return True


def token(sub: str, role: str) -> dict[str, str]:
    now = int(time.time())
    return {
        "Authorization": "Bearer "
        + jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600}, SETTINGS.jwt_secret, algorithm="HS256")
    }


def add(repo: InMemoryReservationRepository, n: int = 0, **over) -> dict:
    """A reservation row in the same shape the MySQL repository returns. n orders them by booking time."""
    rid = over.pop("reservation_id", f"reservation-{n:04d}")
    row = {
        "reservation_id": rid,
        "property_id": PROPERTY,
        "guest_id": GUEST,
        "host_id": HOST,
        "check_in": TODAY + timedelta(days=30 + n),
        "check_out": TODAY + timedelta(days=33 + n),
        "guest_count": 2,
        "price_breakdown": {"nights": 3, "total": 350.0, "currency": "USD"},
        "booking_datetime": datetime(2026, 11, 1, 12, 0, n, 123000, tzinfo=UTC).replace(tzinfo=None),
        "status": "PENDING",
        "cancelled_by": None,
        "cancellation_reason": None,
        "guest_message": None,
        "ai_task_id": None,
        "row_version": 1,
        "trace_id": f"trace-{n}",
    } | over
    repo.rows[rid] = row
    repo.history_rows[rid] = [
        {
            "from_status": None,
            "to_status": row["status"],
            "changed_by": "system-booking-worker",
            "reason": None,
            "changed_at": row["booking_datetime"],
        }
    ]
    return row


@pytest.fixture
def repo():
    return InMemoryReservationRepository()


@pytest.fixture
def directory():
    return FakeDirectory()


@pytest.fixture
def reviews():
    class Reviews:
        reviewed = set()

        def reviewed_reservations(self, properties, trace_id=None):
            return self.reviewed

    return Reviews()


@pytest.fixture
def client(repo, directory, reviews):
    app = create_booking_app(InMemoryIdempotencyRepository(), None, SETTINGS, repo, directory, reviews=reviews)
    return TestClient(app, raise_server_exceptions=False)


def post(client, path, body, who=(GUEST, "guest")):
    return client.post(path, json=body, headers=token(*who) if who else {})


# ------------------------------------------------------------------------------------------------------ get
def test_the_guest_who_booked_sees_the_reservation_with_its_history(client, repo):
    add(repo, 1, guest_message="Late arrival")
    r = post(client, "/bookings/get", {"reservation_id": "reservation-0001"})
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["reservation_id"] == "reservation-0001" and data["status"] == "PENDING" and data["host_id"] == HOST
    assert data["price_breakdown"]["total"] == 350.0 and data["guest_message"] == "Late arrival"
    assert data["booking_datetime"] == "2026-11-01T12:00:01.123Z" and data["row_version"] == 1
    assert [h["to_status"] for h in data["history"]] == ["PENDING"] and data["history"][0]["from_status"] is None
    assert "idempotency_key" not in data  # internal


def test_the_host_who_owns_the_property_sees_it_too(client, repo):
    add(repo, 1)
    assert post(client, "/bookings/get", {"reservation_id": "reservation-0001"}, (HOST, "host")).status_code == 200


@pytest.mark.parametrize("who", [(OTHER_GUEST, "guest"), (OTHER_HOST, "host"), (HOST, "guest"), (GUEST, "host")])
def test_nobody_else_can_read_it(client, repo, who):
    add(repo, 1)
    r = post(client, "/bookings/get", {"reservation_id": "reservation-0001"}, who)
    assert r.status_code == 403 and r.json()["error"]["code"] == "NOT_OWNER"  # role must match as well as the id


def test_unknown_reservation_is_404_and_no_token_is_401(client, repo):
    r = post(client, "/bookings/get", {"reservation_id": "reservation-nope"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "RESERVATION_NOT_FOUND"
    assert post(client, "/bookings/get", {"reservation_id": "reservation-0001"}, who=None).status_code == 401


def test_a_malformed_body_is_422(client):
    assert post(client, "/bookings/get", {}).status_code == 422
    assert post(client, "/bookings/get", {"reservation_id": "reservation-0001", "extra": 1}).status_code == 422


# ------------------------------------------------------------------------------------------------------ byGuest
def test_a_guest_lists_only_their_own_newest_first(client, repo):
    for n in range(3):
        add(repo, n)
    add(repo, 9, guest_id=OTHER_GUEST)
    r = post(client, "/bookings/byGuest", {"guest_id": GUEST})
    assert r.status_code == 200
    assert [i["reservation_id"] for i in r.json()["data"]] == ["reservation-0002", "reservation-0001", "reservation-0000"]
    assert r.json()["page"] == {"page": 1, "page_size": 20, "total": 3}


def test_by_guest_filters_by_status_and_by_upcoming(client, repo):
    add(repo, 1, status="CONFIRMED")
    add(repo, 2, status="CANCELLED")
    add(repo, 3, status="CONFIRMED", check_in=TODAY - timedelta(days=10), check_out=TODAY - timedelta(days=7))  # finished

    def got(body):
        listed = post(client, "/bookings/byGuest", {"guest_id": GUEST, **body}).json()["data"]
        return sorted(i["reservation_id"] for i in listed)

    assert got({"status": ["CONFIRMED"]}) == ["reservation-0001", "reservation-0003"]
    assert got({"status": ["CONFIRMED", "CANCELLED"], "upcoming": True}) == ["reservation-0001", "reservation-0002"]
    assert got({"upcoming": False}) == ["reservation-0003"]


def test_a_finished_confirmed_stay_carries_a_review_prompt(client, repo):
    add(repo, 1, status="CONFIRMED", check_in=TODAY - timedelta(days=10), check_out=TODAY - timedelta(days=7))
    add(repo, 2, status="CONFIRMED")  # still in the future
    add(repo, 3, status="CANCELLED", check_in=TODAY - timedelta(days=10), check_out=TODAY - timedelta(days=7))
    items = {i["reservation_id"]: i for i in post(client, "/bookings/byGuest", {"guest_id": GUEST}).json()["data"]}
    assert [items[k]["review_prompt"] for k in ("reservation-0001", "reservation-0002", "reservation-0003")] == [
        True,
        False,
        False,
    ]


def test_reviewed_completed_stay_no_longer_invites_duplicate_review(client, repo, reviews):
    add(repo, 1, status="CONFIRMED", check_in=TODAY - timedelta(days=2), check_out=TODAY)
    reviews.reviewed = {"reservation-0001"}
    result = post(client, "/bookings/byGuest", {"guest_id": GUEST})
    assert result.status_code == 200
    assert result.json()["data"][0]["review_prompt"] is False


def test_only_eligible_history_requires_available_review_status(client, repo, reviews):
    def unavailable(*_):
        raise ApiError.unavailable(ErrorCode.DEPENDENCY_UNAVAILABLE, "Review status unavailable")

    reviews.reviewed_reservations = unavailable
    add(repo, 1, status="CONFIRMED")
    assert post(client, "/bookings/byGuest", {"guest_id": GUEST}).status_code == 200
    add(repo, 2, status="CONFIRMED", check_in=TODAY - timedelta(days=2), check_out=TODAY)
    failure = post(client, "/bookings/byGuest", {"guest_id": GUEST})
    assert failure.status_code == 503 and failure.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
    assert post(client, "/bookings/get", {"reservation_id": "reservation-0002"}).status_code == 200


def test_by_guest_pages(client, repo):
    for n in range(5):
        add(repo, n)
    r = post(client, "/bookings/byGuest", {"guest_id": GUEST, "page": 3, "page_size": 2})
    assert [i["reservation_id"] for i in r.json()["data"]] == ["reservation-0000"]
    assert r.json()["page"] == {"page": 3, "page_size": 2, "total": 5}


@pytest.mark.parametrize("who,body", [((GUEST, "guest"), {"guest_id": OTHER_GUEST}), ((HOST, "host"), {"guest_id": HOST})])
def test_by_guest_is_for_the_guest_themselves(client, who, body):
    assert post(client, "/bookings/byGuest", body, who).status_code == 403


@pytest.mark.parametrize("over", [{"page_size": 51}, {"page_size": 0}, {"page": 0}, {"status": ["BOGUS"]}, {"junk": 1}])
def test_by_guest_validates_its_input(client, over):
    assert post(client, "/bookings/byGuest", {"guest_id": GUEST, **over}).status_code == 422


# ---------------------------------------------------------------------------------------------------------- byHost
def test_a_host_lists_pending_requests_across_their_listings_oldest_first(client, repo):
    add(repo, 3)
    add(repo, 1, property_id="property-second")
    add(repo, 2, status="CONFIRMED")
    add(repo, 4, host_id=OTHER_HOST, property_id="property-other")
    r = post(client, "/bookings/byHost", {"host_id": HOST, "status": ["PENDING"]}, (HOST, "host"))
    assert r.status_code == 200
    body = r.json()
    assert [i["reservation_id"] for i in body["data"]] == ["reservation-0001", "reservation-0003"]
    assert body["page"]["total"] == 2
    assert body["data"][0]["property_id"] == "property-second" and body["data"][0]["trace_id"] == "trace-1"
    every = post(client, "/bookings/byHost", {"host_id": HOST, "page_size": 2, "page": 2}, (HOST, "host")).json()
    assert [i["reservation_id"] for i in every["data"]] == ["reservation-0003"] and every["page"]["total"] == 3


def test_by_host_is_only_for_that_host(client, repo):
    add(repo, 1)
    assert post(client, "/bookings/byHost", {"host_id": HOST}, (OTHER_HOST, "host")).status_code == 403
    assert post(client, "/bookings/byHost", {"host_id": HOST}, (GUEST, "guest")).status_code == 403
    assert post(client, "/bookings/byHost", {"host_id": HOST, "status": ["NOPE"]}, (HOST, "host")).status_code == 422


# ------------------------------------------------------------------------------------------------------ byProperty
def test_the_owner_lists_a_propertys_reservations_by_stay_date(client, repo):
    for n in (3, 1, 2):
        add(repo, n, guest_id=GUEST if n != 2 else OTHER_GUEST)  # different guests are all visible to the host
    add(repo, 9, property_id="property-other")
    r = post(client, "/bookings/byProperty", {"property_id": PROPERTY}, (HOST, "host"))
    assert r.status_code == 200
    assert [i["reservation_id"] for i in r.json()["data"]] == ["reservation-0001", "reservation-0002", "reservation-0003"]


def test_by_property_filters_by_status_and_overlap_window(client, repo):
    add(repo, 1, status="CONFIRMED")  # stays TODAY+31 .. +34
    add(repo, 2, status="PENDING")  # +32 .. +35
    add(repo, 10, status="CONFIRMED")  # +40 .. +43

    def got(body):
        listed = post(client, "/bookings/byProperty", {"property_id": PROPERTY, **body}, (HOST, "host")).json()["data"]
        return [i["reservation_id"] for i in listed]

    assert got({"status": ["CONFIRMED"]}) == ["reservation-0001", "reservation-0010"]
    window = {"from": (TODAY + timedelta(days=34)).isoformat(), "to": (TODAY + timedelta(days=41)).isoformat()}
    assert got(window) == ["reservation-0002", "reservation-0010"]  # reservation 1 ends the day the window opens
    assert (
        post(
            client,
            "/bookings/byProperty",
            {"property_id": PROPERTY, "from": "2027-01-10", "to": "2027-01-05"},
            (HOST, "host"),
        ).status_code
        == 422
    )


def test_by_property_errors(client, repo, directory):
    host = (HOST, "host")
    assert (
        post(client, "/bookings/byProperty", {"property_id": "property-nope"}, host).json()["error"]["code"]
        == "PROPERTY_NOT_FOUND"
    )
    assert (
        post(client, "/bookings/byProperty", {"property_id": PROPERTY}, (OTHER_HOST, "host")).status_code == 403
    )  # not the owner
    assert post(client, "/bookings/byProperty", {"property_id": PROPERTY}, (GUEST, "guest")).status_code == 403
    directory.down = True
    r = post(client, "/bookings/byProperty", {"property_id": PROPERTY}, host)
    assert r.status_code == 503 and r.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"


def test_all_four_booking_read_routes_are_in_the_spec_and_nothing_extra_is_exposed(client):
    missing, extra = compare_routes(client.app, load_endpoints("booking-service"))
    assert extra == []
    assert not {
        ("POST", "/bookings/get"),
        ("POST", "/bookings/byGuest"),
        ("POST", "/bookings/byProperty"),
        ("POST", "/bookings/request"),
    } & set(missing)
