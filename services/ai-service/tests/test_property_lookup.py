from __future__ import annotations

import json
from datetime import date

import httpx
import pytest
from app.clients.properties import HttpPropertyLookup
from platform_kit import PermanentError, TransientError


def lookup(status, body=None, transport_error=None):
    requests = []

    def handle(request):
        requests.append(request)
        if transport_error:
            raise transport_error
        return httpx.Response(status, json=body or {}, request=request)

    client = httpx.Client(transport=httpx.MockTransport(handle), base_url="http://property.test")
    return HttpPropertyLookup(
        "http://property.test", "secret", client=client, service_token=lambda: "service-token"
    ), requests


def test_get_returns_the_public_listing():
    client, requests = lookup(200, {"data": {"property_id": "property-1", "city": "San Jose", "status": "ACTIVE"}})
    assert client.get("property-1") == {"property_id": "property-1", "city": "San Jose", "status": "ACTIVE"}
    assert requests[0].url.path == "/properties/get"
    assert json.loads(requests[0].read()) == {"property_id": "property-1"}
    assert "authorization" not in requests[0].headers


@pytest.mark.parametrize("status", [404, 422])
def test_unknown_or_invalid_property_is_none(status):
    client, _ = lookup(status, {"error": {"code": "PROPERTY_NOT_FOUND"}})
    assert client.get("property-1") is None


@pytest.mark.parametrize("status", [500, 503, 429])
def test_server_errors_are_transient(status):
    client, _ = lookup(status)
    with pytest.raises(TransientError):
        client.get("property-1")


def test_transport_failure_is_transient():
    client, _ = lookup(200, transport_error=httpx.ConnectError("refused"))
    with pytest.raises(TransientError):
        client.get("property-1")


@pytest.mark.parametrize("body", [
    {"data": {"property_id": "property-2"}},
    {"data": []},
    {"nothing": True},
])
def test_unreadable_or_different_listing_is_permanent(body):
    client, _ = lookup(200, body)
    with pytest.raises(PermanentError):
        client.get("property-1")


def test_other_refusals_are_permanent():
    client, _ = lookup(403)
    with pytest.raises(PermanentError):
        client.get("property-1")


def test_availability_uses_the_service_token_query():
    client, requests = lookup(200, {"data": {"is_available": False}})
    assert client.is_available("property-1", date(2027, 3, 10), date(2027, 3, 13)) is False
    assert requests[0].url.path == "/properties/availability"
    assert requests[0].headers["Authorization"] == "Bearer service-token"
    assert json.loads(requests[0].read()) == {
        "action": "QUERY", "property_id": "property-1", "start_date": "2027-03-10", "end_date": "2027-03-13",
    }
