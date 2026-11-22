"""US-13 contract tests (in-memory repository): QUERY/BLOCK/UNBLOCK/RESERVE/RELEASE rules, permissions, versions,
idempotency and the availability.updated events. The concurrency proof against MySQL is test_availability_mysql.py."""
import time
from datetime import date, timedelta
from decimal import Decimal

import jwt
import pytest
from app.config import Settings
from app.main import create_property_app
from app.models.property import Property
from app.repository.memory import InMemoryPropertyRepository
from event_contracts import validate_envelope
from fastapi.testclient import TestClient

SETTINGS = Settings(jwt_secret="test-secret-that-is-at-least-32-bytes-long")
PID, HOST = "property-cal", "host-cal"
D = date.today() + timedelta(days=30)


def day(n):
    return (D + timedelta(days=n)).isoformat()


def token(sub, role):
    now = int(time.time())
    raw = jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600}, SETTINGS.jwt_secret, algorithm="HS256")
    return {"Authorization": f"Bearer {raw}"}


HOST_T, SVC_T = token(HOST, "host"), token("booking-service", "service")


@pytest.fixture
def repo():
    r = InMemoryPropertyRepository()
    r.properties[PID] = Property(property_id=PID, host_id=HOST, title="t", description="d", property_type="HOUSE",
                                 address_line="a", city="San Jose", state="CA", capacity=4, bedrooms=2,
                                 bathrooms=Decimal("1"), nightly_price=Decimal("120"), created_datetime=D)
    return r


@pytest.fixture
def client(repo):
    return TestClient(create_property_app(repo=repo, settings=SETTINGS))


def call(client, headers=None, **body):
    return client.post("/properties/availability", json={"property_id": PID, **body}, headers=headers or {})


def reserve(client, rid, a, b):
    return call(client, SVC_T, action="RESERVE", start_date=day(a), end_date=day(b), reservation_id=rid)


def test_query_empty_calendar_is_public(client):
    r = call(client, action="QUERY", start_date=day(0), end_date=day(7))
    assert r.status_code == 200
    assert r.json()["data"] == {"availability_version": 0, "blocked": [], "reserved": [], "is_available": True,
                                "conflicting_nights": []}


def test_reserve_then_overlap_is_409_with_the_conflicting_nights(client):
    first = reserve(client, "res-1", 2, 5)
    assert first.status_code == 200
    assert first.json()["data"]["reserved"] is True and first.json()["data"]["already_reserved"] is False
    clash = reserve(client, "res-2", 4, 6)
    assert clash.status_code == 409 and clash.json()["error"]["code"] == "DATES_UNAVAILABLE"
    assert clash.json()["error"]["details"]["conflicting_nights"] == [day(4)]
    assert reserve(client, "res-3", 5, 7).status_code == 200  # check-out day 5 is free again (end exclusive)


def test_reserve_is_idempotent_per_reservation_id(client, repo):
    a, b = reserve(client, "res-1", 0, 2), reserve(client, "res-1", 0, 2)
    assert b.status_code == 200 and b.json()["data"]["already_reserved"] is True
    assert a.json()["data"]["availability_id"] == b.json()["data"]["availability_id"]
    assert len(repo.outbox) == 1  # the retry wrote nothing
    assert reserve(client, "res-1", 0, 3).status_code == 409  # same id, different nights: refused


def test_release_frees_nights_and_is_idempotent(client):
    reserve(client, "res-1", 0, 3)
    for _ in range(2):
        r = call(client, SVC_T, action="RELEASE", reservation_id="res-1")
        assert r.status_code == 200 and r.json()["data"]["released"] is True
    assert reserve(client, "res-2", 0, 3).status_code == 200
    assert call(client, SVC_T, action="RELEASE", reservation_id="res-unknown").status_code == 404


def test_host_block_unblock_and_query_shape(client):
    b = call(client, HOST_T, action="BLOCK", start_date=day(10), end_date=day(12))
    assert b.status_code == 201
    block_id = b.json()["data"]["availability_id"]
    reserve(client, "res-1", 0, 2)
    q = call(client, action="QUERY", start_date=day(0), end_date=day(30)).json()["data"]
    assert q["blocked"] == [{"availability_id": block_id, "start_date": day(10), "end_date": day(12)}]
    assert q["reserved"] == [{"start_date": day(0), "end_date": day(2)}]  # no reservation id for the public
    assert q["is_available"] is False and q["availability_version"] == 2
    assert call(client, HOST_T, action="BLOCK", start_date=day(1), end_date=day(3)).status_code == 409  # over a booking
    u = call(client, HOST_T, action="UNBLOCK", availability_id=block_id)
    assert u.status_code == 200 and u.json()["data"]["unblocked"] is True
    assert call(client, action="QUERY", start_date=day(10), end_date=day(12)).json()["data"]["is_available"] is True


def test_host_cannot_unblock_a_reservation(client):
    rid = reserve(client, "res-1", 0, 2).json()["data"]["availability_id"]
    r = call(client, HOST_T, action="UNBLOCK", availability_id=rid)
    assert r.status_code == 403


def test_expected_version_mismatch_is_stale_availability(client):
    call(client, HOST_T, action="BLOCK", start_date=day(0), end_date=day(1), expected_version=0)
    r = call(client, HOST_T, action="BLOCK", start_date=day(5), end_date=day(6), expected_version=0)
    assert r.status_code == 409 and r.json()["error"]["code"] == "STALE_AVAILABILITY"
    assert r.json()["error"]["details"]["current_version"] == 1


@pytest.mark.parametrize("headers, body, status, code", [
    ({}, {"action": "BLOCK", "start_date": day(0), "end_date": day(1)}, 401, "UNAUTHENTICATED"),
    (token("host-other", "host"), {"action": "BLOCK", "start_date": day(0), "end_date": day(1)}, 403, "NOT_OWNER"),
    (SVC_T, {"action": "BLOCK", "start_date": day(0), "end_date": day(1)}, 403, "FORBIDDEN"),
    (HOST_T, {"action": "RESERVE", "start_date": day(0), "end_date": day(1), "reservation_id": "res-x"}, 403, "FORBIDDEN"),
    (token("guest-1", "guest"), {"action": "RELEASE", "reservation_id": "res-x"}, 403, "FORBIDDEN"),
])
def test_permissions(client, headers, body, status, code):
    r = call(client, headers, **body)
    assert r.status_code == status and r.json()["error"]["code"] == code


@pytest.mark.parametrize("body", [
    {"action": "QUERY"}, {"action": "BLOCK", "start_date": day(3), "end_date": day(3)},
    {"action": "RESERVE", "start_date": day(0), "end_date": day(31), "reservation_id": "res-x"},
    {"action": "RESERVE", "start_date": day(0), "end_date": day(1)},
    {"action": "BLOCK", "start_date": (date.today() - timedelta(days=2)).isoformat(), "end_date": day(1)},
    {"action": "UNBLOCK"}, {"action": "HOLD", "start_date": day(0), "end_date": day(1)},
])
def test_invalid_requests_are_422(client, body):
    assert call(client, SVC_T, **body).status_code == 422


def test_unknown_property_is_404(client):
    r = client.post("/properties/availability", json={"action": "QUERY", "property_id": "property-x",
                                                      "start_date": day(0), "end_date": day(1)})
    assert r.status_code == 404 and r.json()["error"]["code"] == "PROPERTY_NOT_FOUND"


def test_every_change_emits_one_valid_availability_event(client, repo):
    reserve(client, "res-1", 0, 2)
    block_id = call(client, HOST_T, action="BLOCK", start_date=day(5), end_date=day(6)).json()["data"]["availability_id"]
    call(client, HOST_T, action="UNBLOCK", availability_id=block_id)
    call(client, SVC_T, action="RELEASE", reservation_id="res-1")
    events = [e.envelope for e in repo.outbox]
    assert [e["payload"]["action"] for e in events] == ["RESERVE", "BLOCK", "UNBLOCK", "RELEASE"]
    assert [e["payload"]["availability_version"] for e in events] == [1, 2, 3, 4]
    for e in events:
        validate_envelope(e, "availability.updated")
    assert events[0]["payload"]["reservation_id"] == "res-1" and events[0]["payload"]["source"] == "RESERVATION"
    assert events[3]["idempotency_key"] == f"availability.updated-{PID}-v4"


def test_search_hides_listings_with_held_nights(client):
    reserve(client, "res-1", 0, 2)
    found = client.post("/properties/search", json={"check_in": day(1), "check_out": day(3)}).json()["data"]
    assert found == []
    found = client.post("/properties/search", json={"check_in": day(2), "check_out": day(3)}).json()["data"]
    assert [p["property_id"] for p in found] == [PID]
