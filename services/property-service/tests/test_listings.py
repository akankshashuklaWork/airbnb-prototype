"""US-11 parts 1-2 contract tests: create/get/update/delete listings, ownership, validation, versions, outbox events."""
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
    # All done: save/saved landed with US-06 (facets came with US-42, for the search suggestions).
    assert missing == []  # every property-service endpoint in the spec now exists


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


def test_owner_updates_and_row_version_increases(client):
    pid = create(client)["property_id"]
    r = client.post("/properties/update", json={"property_id": pid, "nightly_price": 150, "amenities": ["pool"]},
                    headers=token(HOST, "host"))
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["nightly_price"] == 150.0 and data["amenities"] == ["pool"] and data["row_version"] == 2
    assert data["title"] == "Sunny loft near downtown"  # untouched fields keep their value


@pytest.mark.parametrize("typed, stored", [
    ("SAN JOSE", "San Jose"), ("san  jose ", "San Jose"), ("San Jose", "San Jose"), ("McAllen", "McAllen"),
])
def test_city_typed_in_one_case_is_stored_capitalised(client, typed, stored):
    created = create(client, city=typed)
    assert created["city"] == stored
    r = client.post("/properties/update", json={"property_id": created["property_id"], "city": typed.lower()},
                    headers=token(HOST, "host"))
    assert r.status_code == 200 and r.json()["data"]["city"] == stored.title()


def test_update_rejects_a_blank_city(client):
    pid = create(client)["property_id"]
    r = client.post("/properties/update", json={"property_id": pid, "city": "   "}, headers=token(HOST, "host"))
    assert r.status_code == 422


@pytest.mark.parametrize("who, role, code", [(OTHER_HOST, "host", "NOT_OWNER"), (GUEST, "guest", "FORBIDDEN")])
def test_only_the_owner_can_update_or_delete(client, who, role, code):
    pid = create(client)["property_id"]
    for path, body in [("/properties/update", {"property_id": pid, "title": "Mine now"}),
                       ("/properties/delete", {"property_id": pid})]:
        r = client.post(path, json=body, headers=token(who, role))
        assert r.status_code == 403 and r.json()["error"]["code"] == code
    assert client.post("/properties/get", json={"property_id": pid}).json()["data"]["title"] != "Mine now"


def test_stale_expected_row_version_is_409_and_changes_nothing(client):
    pid = create(client)["property_id"]
    first = client.post("/properties/update", json={"property_id": pid, "title": "A", "expected_row_version": 1},
                        headers=token(HOST, "host"))
    assert first.status_code == 200
    second = client.post("/properties/update", json={"property_id": pid, "title": "B", "expected_row_version": 1},
                         headers=token(HOST, "host"))
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "STALE_VERSION"
    assert second.json()["error"]["details"]["current_version"] == 2
    assert client.post("/properties/get", json={"property_id": pid}).json()["data"]["title"] == "A"


@pytest.mark.parametrize("body", [{}, {"title": None}, {"nightly_price": None}])
def test_update_needs_a_real_change(client, body):
    pid = create(client)["property_id"]
    r = client.post("/properties/update", json={"property_id": pid, **body}, headers=token(HOST, "host"))
    assert r.status_code == 422


def test_soft_delete_hides_listing_and_blocks_further_edits(client, repo):
    pid = create(client)["property_id"]
    r = client.post("/properties/delete", json={"property_id": pid}, headers=token(HOST, "host"))
    assert r.status_code == 200 and r.json()["data"] == {"property_id": pid, "status": "DELETED"}
    assert repo.properties[pid].status == "DELETED"  # row kept for old reservations and reviews
    assert client.post("/properties/get", json={"property_id": pid}).status_code == 404
    again = client.post("/properties/delete", json={"property_id": pid}, headers=token(HOST, "host"))
    assert again.status_code == 404


def test_every_change_writes_one_valid_property_updated_event(client, repo):
    pid = create(client)["property_id"]
    client.post("/properties/update", json={"property_id": pid, "nightly_price": 199.5}, headers=token(HOST, "host"))
    client.post("/properties/delete", json={"property_id": pid}, headers=token(HOST, "host"))
    assert [e.topic for e in repo.outbox] == ["property.updated"] * 3
    for event in repo.outbox:
        validate_envelope(event.envelope, "property.updated")  # consumers will accept it
        assert event.msg_key == pid
    created, priced, deleted = (e.envelope for e in repo.outbox)
    assert created["idempotency_key"] == f"property.updated-{pid}-v1" and "old" not in created["payload"]
    assert priced["payload"]["changed_fields"] == ["nightly_price"]
    assert priced["payload"]["old"] == {"nightly_price": 180.0} and priced["payload"]["new"] == {"nightly_price": 199.5}
    assert deleted["payload"]["new"] == {"status": "DELETED"} and deleted["payload"]["row_version"] == 3


def test_event_carries_the_request_trace_id(client, repo):
    r = client.post("/properties/create", json=listing(), headers={**token(HOST, "host"), "X-Trace-Id": "trace-demo-00001"})
    assert r.json()["trace_id"] == "trace-demo-00001"
    assert repo.outbox[-1].envelope["trace_id"] == "trace-demo-00001"


def test_rejected_update_writes_no_event(client, repo):
    pid = create(client)["property_id"]
    client.post("/properties/update", json={"property_id": pid, "title": "x"}, headers=token(OTHER_HOST, "host"))
    client.post("/properties/update", json={"property_id": pid, "title": "x", "expected_row_version": 9},
                headers=token(HOST, "host"))
    assert len(repo.outbox) == 1  # only the create


def test_rejected_create_writes_no_event(client, repo):
    client.post("/properties/create", json=listing(), headers=token(GUEST, "guest"))
    client.post("/properties/create", json=listing(capacity=99), headers=token(HOST, "host"))
    assert repo.outbox == [] and repo.properties == {}
