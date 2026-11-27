"""US-06 contract tests (in-memory repository): save/unsave, the saved list, the `saved` flag on search,
and exactly one property.saved event per REAL change (the counter worker depends on that)."""
import time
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
GUEST, OTHER = "guest-aaa", "guest-bbb"


def token(sub, role="guest"):
    now = int(time.time())
    raw = jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600}, SETTINGS.jwt_secret, algorithm="HS256")
    return {"Authorization": f"Bearer {raw}"}


def prop(pid, **kw):
    base = dict(property_id=pid, host_id="host-a", title=pid, description="d", property_type="APARTMENT",
                address_line="1 St", city="San Jose", state="CA", capacity=2, bedrooms=1, bathrooms=Decimal("1"),
                nightly_price=Decimal("100"), created_datetime="2026-11-01T00:00:00Z")
    return Property(**(base | kw))


@pytest.fixture
def repo():
    r = InMemoryPropertyRepository()
    for p in [prop("property-1"), prop("property-2"), prop("property-3"), prop("property-gone", status="DELETED")]:
        r.properties[p.property_id] = p
    return r


@pytest.fixture
def client(repo):
    return TestClient(create_property_app(repo=repo, settings=SETTINGS))


def save(client, pid, action="save", who=GUEST, role="guest"):
    return client.post("/properties/save", json={"property_id": pid, "action": action}, headers=token(who, role))


def events(repo):
    return [e.envelope for e in repo.outbox if e.topic == "property.saved"]


def test_save_then_unsave_writes_one_valid_event_each(client, repo):
    assert save(client, "property-1").json()["data"] == {"property_id": "property-1", "saved": True}
    assert save(client, "property-1", "unsave").json()["data"] == {"property_id": "property-1", "saved": False}
    got = events(repo)
    assert [e["payload"]["action"] for e in got] == ["saved", "unsaved"]
    for e in got:
        validate_envelope(e, "property.saved")
        assert e["payload"]["guest_id"] == GUEST
    assert [e["idempotency_key"] for e in got] == [f"property.saved-{GUEST}-property-1-saved-1",
                                                   f"property.saved-{GUEST}-property-1-unsaved-2"]


def test_repeating_the_same_action_changes_nothing_and_writes_no_event(client, repo):
    for _ in range(3):
        assert save(client, "property-1").json()["data"]["saved"] is True
    assert save(client, "property-2", "unsave").json()["data"]["saved"] is False  # never saved: nothing to undo
    assert len(events(repo)) == 1  # only the first real save


def test_save_unsave_save_gets_distinct_keys(client, repo):
    for action in ("save", "unsave", "save"):
        save(client, "property-1", action)
    keys = [e["idempotency_key"] for e in events(repo)]
    assert len(set(keys)) == 3 and keys[-1].endswith("-saved-3")


def test_saved_list_is_mine_only_newest_first_and_paged(client):
    for pid in ("property-1", "property-2", "property-3"):
        save(client, pid)
    save(client, "property-3", who=OTHER)
    r = client.post("/properties/saved", json={"page": 1, "page_size": 2}, headers=token(GUEST))
    body = r.json()
    assert [p["property_id"] for p in body["data"]] == ["property-3", "property-2"]
    assert body["page"] == {"page": 1, "page_size": 2, "total": 3}
    assert all(p["saved"] is True for p in body["data"])
    other = client.post("/properties/saved", json={}, headers=token(OTHER)).json()["data"]
    assert [p["property_id"] for p in other] == ["property-3"]


def test_search_marks_saved_rows_for_a_signed_in_guest_only(client):
    save(client, "property-2")
    rows = client.post("/properties/search", json={}, headers=token(GUEST)).json()["data"]
    assert {r["property_id"]: r["saved"] for r in rows} == {"property-1": False, "property-2": True, "property-3": False}
    anonymous = client.post("/properties/search", json={}).json()["data"]
    assert all("saved" not in r for r in anonymous)


@pytest.mark.parametrize("pid", ["property-missing", "property-gone"])
def test_unknown_or_deleted_property_is_404(client, pid):
    r = save(client, pid)
    assert r.status_code == 404 and r.json()["error"]["code"] == "PROPERTY_NOT_FOUND"


@pytest.mark.parametrize("path, body", [("/properties/save", {"property_id": "property-1"}), ("/properties/saved", {})])
def test_guests_only(client, path, body):
    assert client.post(path, json=body).status_code == 401
    r = client.post(path, json=body, headers=token("host-a", "host"))
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"


@pytest.mark.parametrize("body", [{"property_id": "property-1", "action": "like"}, {}, {"page_size": 51}])
def test_invalid_requests_are_422(client, body):
    path = "/properties/saved" if "page_size" in body else "/properties/save"
    assert client.post(path, json=body, headers=token(GUEST)).status_code == 422
