"""Snapshot HTTP boundary: complete paging, caller scope and a total deadline."""
from __future__ import annotations

import asyncio
import json
import time

import httpx
import pytest
from app.clients.snapshots import SnapshotClient
from app.config import Settings
from test_dashboards import reservation


def page(rows, number=1, total=None):
    return {"data": rows, "page": {"page": number, "page_size": 50, "total": len(rows) if total is None else total}}


def run(handler, method="guest"):
    client = SnapshotClient(Settings(), transport=httpx.MockTransport(handler))
    return asyncio.run(getattr(client, method)(f"{method}-one", "verified-jwt", "trace-snapshot"))


def test_complete_guest_pages_forward_verified_token_and_trace():
    calls = []

    def handler(request):
        body = json.loads(request.content)
        calls.append(body)
        assert request.headers["Authorization"] == "Bearer verified-jwt"
        assert request.headers["X-Trace-Id"] == "trace-snapshot"
        assert request.url.path == "/bookings/byGuest" and body["guest_id"] == "guest-one"
        rows = [reservation(f"r{i}") for i in range(50)] if body["page"] == 1 else [reservation("r50")]
        return httpx.Response(200, json=page(rows, body["page"], 51))

    assert len(run(handler)) == 51
    assert [b["page"] for b in calls] == [1, 2]
    assert all(set(b) == {"guest_id", "page", "page_size"} for b in calls)


def test_host_reads_all_current_inventory_and_reservations_without_stay_filters():
    paths = []

    def handler(request):
        body = json.loads(request.content)
        paths.append(request.url.path)
        if request.url.path == "/properties/search":
            assert body["host_id"] == "host-one"
            return httpx.Response(200, json=page([{"property_id": "property-one", "nightly_price": 99.1}]))
        assert body == {"property_id": "property-one", "page": 1, "page_size": 50}
        return httpx.Response(200, json=page([reservation("r1")]))

    properties, bookings = run(handler, "host")
    assert len(properties) == len(bookings) == 1
    assert paths == ["/properties/search", "/bookings/byProperty"]


def test_rejected_reservation_without_price_remains_in_guest_history():
    rejected = reservation("r-rejected", "REJECTED", price_breakdown={})
    assert run(lambda _: httpx.Response(200, json=page([rejected]))) == [rejected]


def test_host_rejects_booking_from_another_owner_or_property():
    for fields in ({"host_id": "host-two"}, {"property_id": "property-two"}):
        def handler(request, fields=fields):
            if request.url.path == "/properties/search":
                return httpx.Response(200, json=page([{"property_id": "property-one", "nightly_price": 99}]))
            return httpx.Response(200, json=page([reservation("r1", **fields)]))

        with pytest.raises(ValueError):
            run(handler, "host")


@pytest.mark.parametrize("response", [
    httpx.Response(503), httpx.Response(200, json={"data": []}),
    httpx.Response(200, json=page([], total=1)),
    httpx.Response(200, json=page([reservation("r1", guest_id="guest-two")])),
    httpx.Response(200, json=page([reservation("r1", status="invented")])),
    httpx.Response(200, json=page([reservation("r1", price_breakdown={})])),
])
def test_unavailable_incomplete_malformed_or_foreign_snapshot_cannot_be_empty_success(response):
    with pytest.raises((ValueError, httpx.HTTPError)):
        run(lambda _: response)


@pytest.mark.parametrize("bad", ["duplicate", "total", "page"])
def test_changed_or_repeated_pages_fail_instead_of_silently_truncating(bad):
    def handler(request):
        number = json.loads(request.content)["page"]
        rows = [reservation(f"r{i}") for i in range(50)] if number == 1 else [reservation("r50")]
        if number == 2 and bad == "duplicate":
            rows = [reservation("r0")]
        return httpx.Response(200, json=page(rows, 1 if bad == "page" else number,
                                            52 if number == 2 and bad == "total" else 51))

    with pytest.raises(ValueError):
        run(handler)


def test_deadline_covers_all_dependencies_and_pages_together():
    calls = []

    async def handler(request):
        calls.append(request.url.path)
        await asyncio.sleep(1.1)
        if request.url.path == "/properties/search":
            return httpx.Response(200, json=page([
                {"property_id": "property-one", "nightly_price": 10},
                {"property_id": "property-two", "nightly_price": 20},
            ]))
        return httpx.Response(200, json=page([]))

    started = time.monotonic()
    with pytest.raises(TimeoutError):
        run(handler, "host")
    assert 2.8 < time.monotonic() - started < 3.3
    assert len(calls) == 3
