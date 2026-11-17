"""US-11 part 1 contract tests: create and get listings, auth, validation and the outbox event."""
import time

import jwt
import pytest
from api_contract.conformance import compare_routes, load_endpoints
from app.config import Settings
from app.main import create_property_app
from app.repository.memory import InMemoryPropertyRepository
from event_contracts import validate_envelope
from fastapi.testclient import TestClient

SETTINGS = Settings(jwt_secret="test-secret-that-is-at-least-32-bytes-long")
HOST, OTHER_HOST, GUEST = "host-aaa", "host-bbb", "guest-ccc"


def token(sub: str, role: str, ttl: int = 600) -> dict[str, str]:
    now = int(time.time())
    raw = jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + ttl}, SETTINGS.jwt_secret, algorithm="HS256")
    return {"Authorization": f"Bearer {raw}"}


def listing(**overrides):
    body = {
        "title": "  Sunny loft near downtown ", "description": "Walk to cafes.", "property_type": "LOFT",
        "address_line": "1 Main St", "city": "San Jose", "state": "CA", "capacity": 2, "bedrooms": 1,
        "bathrooms": 1.5, "nightly_price": 180, "cleaning_fee": 40, "amenities": ["wifi", "kitchen", "wifi"],
        "images": [{"url": "https://img.example/1.jpg", "alt_text": "Living room"}],
    }
    return body | overrides


@pytest.fixture
def repo():
    return InMemoryPropertyRepository()


@pytest.fixture
def client(repo):
    return TestClient(create_property_app(repo=repo, settings=SETTINGS))


def create(client, **overrides):
    r = client.post("/properties/create", json=listing(**overrides), headers=token(HOST, "host"))
    assert r.status_code == 201, r.text
    return r.json()["data"]


def test_routes_match_api_spec_so_far():
    missing, extra = compare_routes(create_property_app(settings=SETTINGS), load_endpoints("property-service"))
    assert extra == []
    # Shrinks as M2 stories land: update/delete US-11 part 2, search US-12, availability US-13, save US-06, facets US-43.
    assert [path for _, path in missing] == [
        "/properties/availability", "/properties/delete", "/properties/facets", "/properties/save", "/properties/saved",
        "/properties/search", "/properties/update",
    ]


def test_host_creates_listing_and_anyone_can_get_it(client):
    created = create(client)
    assert created["property_id"].startswith("property-")
    assert created["host_id"] == HOST
    assert created["title"] == "Sunny loft near downtown"  # trimmed
    assert created["amenities"] == ["kitchen", "wifi"]  # de-duplicated
    assert created["nightly_price"] == 180.0 and created["row_version"] == 1 and created["status"] == "ACTIVE"
    got = client.post("/properties/get", json={"property_id": created["property_id"]})  # no token: public
    assert got.status_code == 200 and got.json()["data"] == created


@pytest.mark.parametrize("headers, status, code", [
    ({}, 401, "UNAUTHENTICATED"),
    ({"Authorization": "Bearer not-a-jwt"}, 401, "UNAUTHENTICATED"),
    (token(HOST, "host", ttl=-10), 401, "TOKEN_EXPIRED"),
    (token(GUEST, "guest"), 403, "FORBIDDEN"),
])
def test_create_requires_a_host_token(client, headers, status, code):
    r = client.post("/properties/create", json=listing(), headers=headers)
    assert r.status_code == status and r.json()["error"]["code"] == code


@pytest.mark.parametrize("field, value", [
    ("amenities", ["wifi", "pet_friendly"]),  # not in the vocabulary (REQ-PROP-07)
    ("property_type", "CASTLE"), ("nightly_price", 0), ("nightly_price", 10000.01), ("capacity", 17),
    ("bathrooms", 1.25), ("cleaning_fee", -1), ("status", "DELETED"), ("host_id", "host-zzz"),
])
def test_create_rejects_invalid_fields_with_field_path(client, field, value):
    r = client.post("/properties/create", json=listing(**{field: value}), headers=token(HOST, "host"))
    assert r.status_code == 422
    assert any(f["field"].startswith(field) for f in r.json()["error"]["details"]["fields"])


def test_get_unknown_property_is_404(client):
    r = client.post("/properties/get", json={"property_id": "property-missing"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "PROPERTY_NOT_FOUND"


def test_event_carries_the_request_trace_id(client, repo):
    r = client.post("/properties/create", json=listing(), headers={**token(HOST, "host"), "X-Trace-Id": "trace-demo-00001"})
    assert r.json()["trace_id"] == "trace-demo-00001"
    assert repo.outbox[-1].envelope["trace_id"] == "trace-demo-00001"


def test_create_writes_one_valid_property_updated_event(client, repo):
    pid = create(client)["property_id"]
    assert len(repo.outbox) == 1
    event = repo.outbox[0]
    validate_envelope(event.envelope, "property.updated")  # consumers will accept it
    assert event.topic == "property.updated" and event.msg_key == pid
    payload = event.envelope["payload"]
    assert event.envelope["idempotency_key"] == f"property.updated-{pid}-v1" and "old" not in payload
    assert payload["row_version"] == 1 and payload["city"] == "San Jose" and payload["new"]["nightly_price"] == 180.0


def test_rejected_create_writes_no_event(client, repo):
    client.post("/properties/create", json=listing(), headers=token(GUEST, "guest"))
    client.post("/properties/create", json=listing(capacity=99), headers=token(HOST, "host"))
    assert repo.outbox == [] and repo.properties == {}
