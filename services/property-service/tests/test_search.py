"""US-12 search contract tests (in-memory repository): every filter, sort, paging, validation, host_id rule, meta."""
import time
from datetime import date, timedelta
from decimal import Decimal

import jwt
import pytest
from app.config import Settings
from app.main import create_property_app
from app.models.property import Property
from app.repository.memory import InMemoryPropertyRepository
from fastapi.testclient import TestClient

SETTINGS = Settings(jwt_secret="test-secret-that-is-at-least-32-bytes-long")
TODAY = date.today()


def token(sub, role):
    now = int(time.time())
    raw = jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600}, SETTINGS.jwt_secret, algorithm="HS256")
    return {"Authorization": f"Bearer {raw}"}


def prop(pid, **kw):
    base = dict(property_id=pid, host_id="host-a", title=pid, description="d", property_type="APARTMENT",
                address_line="1 St", city="San Jose", state="CA", capacity=2, bedrooms=1, bathrooms=Decimal("1"),
                nightly_price=Decimal("100"), amenities=["wifi"], rating=Decimal("4.0"), created_datetime=TODAY,
                images=[{"url": f"https://img.example/{i}.jpg", "alt_text": str(i)} for i in range(7)])
    return Property(**(base | kw))


@pytest.fixture
def repo():
    r = InMemoryPropertyRepository()
    for p in [
        prop("property-01", nightly_price=Decimal("90"), rating=Decimal("4.9"), amenities=["wifi", "kitchen", "parking"]),
        prop("property-02", nightly_price=Decimal("250"), rating=Decimal("4.5"), property_type="HOUSE", capacity=6),
        prop("property-03", nightly_price=Decimal("150"), rating=Decimal("4.9"), amenities=["kitchen", "parking"]),
        prop("property-04", city="Austin", state="TX", nightly_price=Decimal("120")),
        prop("property-05", status="INACTIVE"),
        prop("property-06", status="DELETED"),
        prop("property-07", host_id="host-b", status="DRAFT", nightly_price=Decimal("60")),
    ]:
        r.properties[p.property_id] = p
    r.booked_nights["property-03"] = {TODAY + timedelta(days=10)}
    return r


@pytest.fixture
def client(repo):
    return TestClient(create_property_app(repo=repo, settings=SETTINGS))


def ids(client, body=None, headers=None):
    r = client.post("/properties/search", json=body or {}, headers=headers or {})
    assert r.status_code == 200, r.text
    return [row["property_id"] for row in r.json()["data"]]


def test_default_is_active_only_sorted_by_rating_then_price(client):
    assert ids(client) == ["property-01", "property-03", "property-02", "property-04"]


@pytest.mark.parametrize("body, expected", [
    ({"city": "san jose"}, ["property-01", "property-03", "property-02"]),  # case-insensitive, like MySQL's collation
    ({"min_price": 100, "max_price": 200}, ["property-03", "property-04"]),
    ({"property_type": "HOUSE"}, ["property-02"]),
    ({"guests": 3}, ["property-02"]),
    ({"amenities": ["kitchen", "parking"]}, ["property-01", "property-03"]),  # ALL listed amenities required
    ({"min_rating": 4.6}, ["property-01", "property-03"]),
    ({"check_in": str(TODAY + timedelta(days=9)), "check_out": str(TODAY + timedelta(days=11))},
     ["property-01", "property-02", "property-04"]),  # property-03 has the 10th booked
    ({"check_in": str(TODAY + timedelta(days=11)), "check_out": str(TODAY + timedelta(days=12))},
     ["property-01", "property-03", "property-02", "property-04"]),  # check-out day itself is free (end exclusive)
    ({"city": "San Jose", "amenities": ["parking"], "max_price": 100}, ["property-01"]),
    ({"city": "Nowhere"}, []),
])
def test_each_filter(client, body, expected):
    assert ids(client, body) == expected


@pytest.mark.parametrize("sort, expected", [
    ("price_asc", ["property-01", "property-04", "property-03", "property-02"]),
    ("price_desc", ["property-02", "property-03", "property-04", "property-01"]),
])
def test_price_sorts(client, sort, expected):
    assert ids(client, {"sort": sort}) == expected


def test_paging_meta_and_card_shape(client):
    r = client.post("/properties/search", json={"page": 2, "page_size": 3,
                                                "check_in": str(TODAY + timedelta(days=1)),
                                                "check_out": str(TODAY + timedelta(days=2))})
    body = r.json()
    assert [row["property_id"] for row in body["data"]] == ["property-04"]
    assert body["page"] == {"page": 2, "page_size": 3, "total": 4}
    assert body["meta"]["cache"] == "BYPASS" and body["meta"]["strategy"] == "mysql_indexed"
    assert r.headers["X-Cache"] == "BYPASS"
    row = body["data"][0]
    assert len(row["images"]) == 5 and "description" not in row and "address_line" not in row
    assert row["available_for_dates"]["check_in"] == str(TODAY + timedelta(days=1))


def test_host_sees_own_draft_and_inactive_listings_with_host_id(client):
    assert ids(client, {"host_id": "host-a"}, token("host-a", "host")) == [
        "property-01", "property-03", "property-02", "property-05", "property-04"]  # 05 and 04 tie on rating: cheaper first
    assert ids(client, {"host_id": "host-b"}, token("host-b", "host")) == ["property-07"]


@pytest.mark.parametrize("headers, status", [
    ({}, 401), (token("host-b", "host"), 403), (token("host-a", "guest"), 403)])
def test_host_id_filter_needs_that_hosts_token(client, headers, status):
    r = client.post("/properties/search", json={"host_id": "host-a"}, headers=headers)
    assert r.status_code == status


def test_a_bad_token_on_public_search_is_401_not_ignored(client):
    r = client.post("/properties/search", json={}, headers={"Authorization": "Bearer junk"})
    assert r.status_code == 401


@pytest.mark.parametrize("body", [
    {"page_size": 51}, {"page": 0}, {"check_in": str(TODAY + timedelta(days=1))},
    {"check_in": str(TODAY + timedelta(days=5)), "check_out": str(TODAY + timedelta(days=5))},
    {"check_in": str(TODAY + timedelta(days=1)), "check_out": str(TODAY + timedelta(days=32))},
    {"check_in": str(TODAY - timedelta(days=1)), "check_out": str(TODAY + timedelta(days=1))},
    {"min_price": 300, "max_price": 100}, {"amenities": ["pet_friendly"]}, {"sort": "random"}, {"colour": "blue"},
])
def test_invalid_search_is_422(client, body):
    assert client.post("/properties/search", json=body).status_code == 422
