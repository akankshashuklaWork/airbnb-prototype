from __future__ import annotations

import asyncio
import os
import uuid
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from app.clients.properties import PropertyDirectory
from app.config import Settings
from app.domain.market import MARKET_EVENT_TYPES, funnel, geo, geo_by_property, standing_bookings, top_properties
from fakes import FakeKafkaStats, MemoryStore
from fastapi.testclient import TestClient
from test_ingest import FakeKafka, bearer, make_app

NOW = datetime(2027, 1, 31, 12, 0, tzinfo=UTC)


def event(event_type, days_ago=1.0, timestamp=None, **payload):
    moment = timestamp if timestamp is not None else NOW - timedelta(days=days_ago)
    return {"event_type": event_type, "timestamp": moment, "payload": payload}


def viewed(property_id, host="host-1", city="San Jose", days_ago=1.0, timestamp=None):
    return event("property.viewed", days_ago, timestamp, property_id=property_id, host_id=host, city=city)


def approved(reservation, property_id, total, host="host-1", city="San Jose", days_ago=1.0):
    return event("booking.approved", days_ago, reservation_id=reservation, property_id=property_id,
                 host_id=host, city=city, total=total)


def cancelled(reservation, property_id, previous="CONFIRMED", days_ago=0.5):
    return event("booking.cancelled", days_ago, reservation_id=reservation, property_id=property_id,
                 previous_status=previous, cancelled_by="guest")


EVENTS = [
    viewed("p-1"), viewed("p-1"), viewed("p-1", days_ago=2), viewed("p-2"), viewed("p-2"),
    viewed("p-3", host="host-2", city="Fresno"),
    viewed("p-1", days_ago=40),
    viewed("p-1", timestamp=NOW + timedelta(hours=1)),
    event("property.saved", property_id="p-1", guest_id="g-1", action="saved"),
    event("property.saved", property_id="p-1", guest_id="g-1", action="unsaved"),
    event("property.saved", property_id="p-2", guest_id="g-2", action="saved"),
    event("booking.requested", reservation_id="r-1", property_id="p-1", guest_id="g-1"),
    event("booking.requested", reservation_id="r-2", property_id="p-1", guest_id="g-2"),
    event("booking.requested", reservation_id="r-3", property_id="p-2", guest_id="g-3"),
    event("booking.requested", reservation_id="r-4", property_id="p-3", guest_id="g-4"),
    approved("r-1", "p-1", 300),
    approved("r-2", "p-1", 450.5),
    approved("r-3", "p-2", 800),
    approved("r-4", "p-3", 200, host="host-2", city="Fresno"),
    approved("r-old", "p-2", 999, days_ago=45),
    cancelled("r-2", "p-1"),
    cancelled("r-9", "p-2", previous="PENDING"),
    {"event_type": "property.viewed", "timestamp": NOW, "payload": "broken"},
    {"event_type": "property.viewed", "timestamp": "not a time", "payload": {"property_id": "p-9"}},
]


def test_views_count_only_the_window_and_rank_by_value_then_id():
    assert top_properties(EVENTS, "views", NOW, 30) == [
        {"property_id": "p-1", "value": 3},
        {"property_id": "p-2", "value": 2},
        {"property_id": "p-3", "value": 1},
    ]
    assert top_properties(EVENTS, "views", NOW, 30, limit=1) == [{"property_id": "p-1", "value": 3}]
    assert top_properties(EVENTS, "views", NOW, 1.5) == [
        {"property_id": "p-1", "value": 2},
        {"property_id": "p-2", "value": 2},
        {"property_id": "p-3", "value": 1},
    ]


def test_city_filter_ignores_case_and_spaces():
    assert top_properties(EVENTS, "views", NOW, 30, city=" fresno ") == [{"property_id": "p-3", "value": 1}]
    assert top_properties(EVENTS, "bookings", NOW, 30, city="San Jose") == [
        {"property_id": "p-1", "value": 1},
        {"property_id": "p-2", "value": 1},
    ]


def test_bookings_and_revenue_subtract_a_cancellation_after_approval():
    assert set(standing_bookings(EVENTS, NOW, 30)) == {"r-1", "r-3", "r-4"}
    assert top_properties(EVENTS, "bookings", NOW, 30) == [
        {"property_id": "p-1", "value": 1},
        {"property_id": "p-2", "value": 1},
        {"property_id": "p-3", "value": 1},
    ]
    assert top_properties(EVENTS, "revenue", NOW, 30) == [
        {"property_id": "p-2", "value": 800.0},
        {"property_id": "p-1", "value": 300.0},
        {"property_id": "p-3", "value": 200.0},
    ]


def test_cancellation_after_now_does_not_count_yet_and_bad_totals_are_skipped():
    rows = [approved("r-1", "p-1", 100), cancelled("r-1", "p-1", days_ago=-1), approved("r-2", "p-2", "x")]
    assert top_properties(rows, "bookings", NOW, 30) == [
        {"property_id": "p-1", "value": 1},
        {"property_id": "p-2", "value": 1},
    ]
    assert top_properties(rows, "revenue", NOW, 30) == [{"property_id": "p-1", "value": 100.0}]
    with pytest.raises(ValueError):
        top_properties(rows, "clicks", NOW, 30)


def test_funnel_for_everything_a_host_and_one_property():
    assert funnel(EVENTS, NOW, 30) == {
        "views": 6, "saves": 2, "requests": 4, "approved": 4,
        "conversion": {"view_to_request": 0.6667, "request_to_approved": 1.0},
    }
    assert funnel(EVENTS, NOW, 30, host_id="host-1") == {
        "views": 5, "saves": 2, "requests": 3, "approved": 3,
        "conversion": {"view_to_request": 0.6, "request_to_approved": 1.0},
    }
    assert funnel(EVENTS, NOW, 30, property_id="p-2")["views"] == 2
    assert funnel(EVENTS, NOW, 30, host_id="host-2", property_id="p-1") == {
        "views": 0, "saves": 0, "requests": 0, "approved": 0,
        "conversion": {"view_to_request": None, "request_to_approved": None},
    }


def test_geo_groups_by_city_and_state_and_averages_known_coordinates():
    per = geo_by_property(EVENTS, "views", NOW, 30)
    assert per == {
        "p-1": {"city": "San Jose", "value": 3},
        "p-2": {"city": "San Jose", "value": 2},
        "p-3": {"city": "Fresno", "value": 1},
    }
    directory = {
        "p-1": {"city": "San Jose", "state": "CA", "latitude": 37.30, "longitude": -121.90},
        "p-2": {"city": "San Jose", "state": "CA", "latitude": 37.40, "longitude": -121.80},
        "p-3": None,
    }
    assert geo(per, directory) == [
        {"city": "San Jose", "state": "CA", "lat": 37.35, "lng": -121.85, "value": 5},
        {"city": "Fresno", "state": None, "lat": None, "lng": None, "value": 1},
    ]
    assert geo_by_property(EVENTS, "bookings", NOW, 30) == {
        "p-1": {"city": "San Jose", "value": 1},
        "p-2": {"city": "San Jose", "value": 1},
        "p-3": {"city": "Fresno", "value": 1},
    }
    with pytest.raises(ValueError):
        geo_by_property(EVENTS, "revenue", NOW, 30)


class Directory:
    def __init__(self, listings):
        self.listings, self.down, self.calls = listings, False, []

    async def listings_for(self, property_ids, trace_id):
        self.calls.append(sorted(property_ids))
        if self.down:
            raise RuntimeError("property-service down")
        return {property_id: self.listings.get(property_id) for property_id in property_ids}


def make():
    store = MemoryStore()
    store.events = list(EVENTS)
    app = make_app(FakeKafka(), [], store)
    directory = Directory({
        "p-1": {"property_id": "p-1", "title": "Garden studio", "city": "San Jose", "state": "CA",
                "latitude": 37.3, "longitude": -121.9},
        "p-2": {"property_id": "p-2", "title": "Loft", "city": "San Jose", "state": "CA",
                "latitude": None, "longitude": None},
    })
    app.state.properties = type("D", (), {"listings": staticmethod(directory.listings_for)})()
    app.state.kafka_stats, app.state.clock = FakeKafkaStats(), lambda: NOW
    return TestClient(app, raise_server_exceptions=False), store, directory


def test_endpoints_need_a_signed_in_caller_and_valid_parameters():
    client, _, _ = make()
    assert client.get("/analytics/properties/top?metric=views").status_code == 401
    guest = bearer("guest-1", "guest")
    for url in (
        "/analytics/properties/top", "/analytics/properties/top?metric=clicks",
        "/analytics/properties/top?metric=views&limit=51", "/analytics/properties/top?metric=views&days=0",
        "/analytics/geo?metric=revenue", "/analytics/funnel?days=91", "/analytics/funnel?host_id=h",
    ):
        assert client.get(url, headers=guest).status_code == 422, url


def test_top_properties_returns_titles_and_null_for_a_deleted_listing():
    client, _, directory = make()
    body = client.get("/analytics/properties/top?metric=revenue", headers=bearer("host-9", "host")).json()["data"]
    assert body == [
        {"property_id": "p-2", "title": "Loft", "value": 800.0},
        {"property_id": "p-1", "title": "Garden studio", "value": 300.0},
        {"property_id": "p-3", "title": None, "value": 200.0},
    ]
    assert directory.calls == [["p-1", "p-2", "p-3"]]


def test_funnel_and_geo_over_http():
    client, _, _ = make()
    guest = bearer("guest-1", "guest")
    host_funnel = client.get("/analytics/funnel?host_id=host-1", headers=guest).json()["data"]
    assert host_funnel["views"] == 5 and host_funnel["conversion"]["view_to_request"] == 0.6
    places = client.get("/analytics/geo?metric=views", headers=guest).json()["data"]
    assert places == [
        {"city": "San Jose", "state": "CA", "lat": 37.3, "lng": -121.9, "value": 5},
        {"city": "Fresno", "state": None, "lat": None, "lng": None, "value": 1},
    ]


def test_store_and_property_service_outages_are_reported():
    client, store, directory = make()
    guest = bearer("guest-1", "guest")
    directory.down = True
    response = client.get("/analytics/properties/top?metric=views", headers=guest)
    assert response.status_code == 503 and response.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
    assert client.get("/analytics/funnel", headers=guest).status_code == 200
    store.down = True
    response = client.get("/analytics/funnel", headers=guest)
    assert response.status_code == 503 and response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def directory_with(handler):
    settings = Settings(property_base_url="http://property.test")
    return PropertyDirectory(settings, transport=httpx.MockTransport(handler))


def test_property_directory_reads_public_listings_and_maps_missing_ones_to_none():
    seen = []

    def handler(request):
        seen.append((request.url.path, request.read(), request.headers.get("authorization")))
        property_id = request.read().decode().split('"')[3]
        if property_id == "gone":
            return httpx.Response(404, json={"error": {"code": "PROPERTY_NOT_FOUND"}})
        return httpx.Response(200, json={"data": {"property_id": property_id, "title": property_id.upper()}})

    result = asyncio.run(directory_with(handler).listings(["b", "gone", "b"], "trace-1234567890"))
    assert result == {"b": {"property_id": "b", "title": "B"}, "gone": None}
    assert len(seen) == 2 and all(path == "/properties/get" and auth is None for path, _, auth in seen)
    assert asyncio.run(directory_with(handler).listings([], "trace-1234567890")) == {}


@pytest.mark.parametrize("response", [
    httpx.Response(500),
    httpx.Response(200, json={"data": {"property_id": "other"}}),
])
def test_property_directory_failures_raise(response):
    with pytest.raises((httpx.HTTPStatusError, ValueError)):
        asyncio.run(directory_with(lambda request: response).listings(["p-1"], "trace-1234567890"))


@pytest.fixture
def mongo():
    from pymongo import MongoClient

    url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
    try:
        client = MongoClient(url, serverSelectionTimeoutMS=1500, tz_aware=True)
        client.admin.command("ping")
    except Exception as exc:
        pytest.skip(f"MongoDB not reachable: {exc}")
    name = f"market_test_{uuid.uuid4().hex}"
    yield client[name]
    client.drop_database(name)
    client.close()


def test_market_events_on_real_mongo_reads_clean_rows_with_either_timestamp_type(mongo):
    from app.store.mongo import MongoStore

    mongo["event_log"].insert_many([
        {**viewed("p-1"), "topic": "property.viewed"},
        {**viewed("p-2"), "timestamp": (NOW - timedelta(days=1)).isoformat().replace("+00:00", "Z")},
        {**viewed("p-3"), "malformed": True},
        {**viewed("p-4"), "is_dlq": True},
        {**event("message.sent", sender_id="a"), "topic": "message.sent"},
    ])
    rows = MongoStore(mongo).market_events(MARKET_EVENT_TYPES)
    assert sorted(row["payload"]["property_id"] for row in rows) == ["p-1", "p-2"]
    assert all("_id" not in row for row in rows)
    assert top_properties(rows, "views", NOW, 30) == [
        {"property_id": "p-1", "value": 1},
        {"property_id": "p-2", "value": 1},
    ]
