"""US-19 part 2b unit tests: the HTTP client the worker uses to ask property-service (httpx's mock transport, no network).

Run from the repo root:  .venv/bin/python -m pytest services/booking-service/tests/test_property_client.py -q
"""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal

import httpx
import pytest
from app.clients.property_client import HttpPropertyDirectory
from platform_kit import PermanentError, TransientError

PROPERTY = {
    "property_id": "property-abc123",
    "host_id": "host-9",
    "status": "ACTIVE",
    "capacity": 4,
    "nightly_price": 99.99,
    "cleaning_fee": 20.5,
    "instant_book": True,
    "title": "ignored extra fields are fine",
}


def directory(handler) -> tuple[HttpPropertyDirectory, list[httpx.Request]]:
    seen: list[httpx.Request] = []

    def wrapper(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    client = httpx.Client(base_url="http://property.test", transport=httpx.MockTransport(wrapper))
    return HttpPropertyDirectory("http://property.test", client=client), seen


def reply(status: int, body=None):
    return lambda request: httpx.Response(status, json=body if body is not None else {})


# ------------------------------------------------------------------------------------------------ get_property
def test_a_property_is_read_with_exact_money():
    d, seen = directory(reply(200, {"data": PROPERTY}))
    p = d.get_property("property-abc123")
    assert (p.property_id, p.host_id, p.status, p.capacity, p.instant_book) == (
        "property-abc123",
        "host-9",
        "ACTIVE",
        4,
        True,
    )
    assert p.nightly_price == Decimal("99.99") and p.cleaning_fee == Decimal("20.5")  # not 99.9900000001
    assert seen[0].url.path == "/properties/get" and json.loads(seen[0].content) == {"property_id": "property-abc123"}


def test_an_unknown_property_is_a_business_answer_not_an_error():
    d, _ = directory(reply(404, {"error": {"code": "PROPERTY_NOT_FOUND"}}))
    assert d.get_property("property-nope") is None


@pytest.mark.parametrize("status", [500, 502, 503, 429])
def test_server_trouble_is_transient_so_the_platform_retries(status):
    d, _ = directory(reply(status))
    with pytest.raises(TransientError):
        d.get_property("property-abc123")


@pytest.mark.parametrize("error", [httpx.ConnectError("refused"), httpx.ReadTimeout("slow"), httpx.ConnectTimeout("slow")])
def test_an_unreachable_service_is_transient(error):
    def boom(request):
        raise error

    d, _ = directory(boom)
    with pytest.raises(TransientError):
        d.get_property("property-abc123")
    with pytest.raises(TransientError):
        d.dates_available("property-abc123", date(2027, 1, 5), date(2027, 1, 7))


@pytest.mark.parametrize("status,body", [(422, {"error": {"code": "VALIDATION_ERROR"}}), (401, {}), (403, {})])
def test_a_refusal_is_permanent_because_retrying_cannot_help(status, body):
    d, _ = directory(reply(status, body))
    with pytest.raises(PermanentError):
        d.get_property("property-abc123")


@pytest.mark.parametrize(
    "body",
    [
        {"data": {"property_id": "x"}},
        {"nope": 1},
        {"data": {**PROPERTY, "capacity": "many"}},
        {"data": {**PROPERTY, "nightly_price": "free"}},
    ],
)
def test_a_nonsense_answer_is_permanent(body):
    d, _ = directory(reply(200, body))
    with pytest.raises(PermanentError):
        d.get_property("property-abc123")


# ------------------------------------------------------------------------------------------------ dates_available
def test_the_availability_query_sends_the_dates_and_reads_the_answer():
    d, seen = directory(reply(200, {"data": {"is_available": False, "conflicting_nights": ["2027-01-05"]}}))
    assert d.dates_available("property-abc123", date(2027, 1, 5), date(2027, 1, 7)) is False
    assert json.loads(seen[0].content) == {
        "action": "QUERY",
        "property_id": "property-abc123",
        "start_date": "2027-01-05",
        "end_date": "2027-01-07",
    }
    d2, _ = directory(reply(200, {"data": {"is_available": True, "conflicting_nights": []}}))
    assert d2.dates_available("property-abc123", date(2027, 1, 5), date(2027, 1, 7)) is True


def test_availability_failures_are_classified_like_get():
    with pytest.raises(TransientError):
        directory(reply(503))[0].dates_available("property-abc123", date(2027, 1, 5), date(2027, 1, 7))
    with pytest.raises(TransientError):  # a listing that vanished between the two calls: retry finds out properly
        directory(reply(404))[0].dates_available("property-abc123", date(2027, 1, 5), date(2027, 1, 7))
    with pytest.raises(PermanentError):
        directory(reply(200, {"data": {"blocked": []}}))[0].dates_available(
            "property-abc123", date(2027, 1, 5), date(2027, 1, 7)
        )
    with pytest.raises(PermanentError):
        directory(reply(422))[0].dates_available("property-abc123", date(2027, 1, 5), date(2027, 1, 7))
