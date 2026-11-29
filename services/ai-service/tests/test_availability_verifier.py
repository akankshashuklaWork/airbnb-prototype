from __future__ import annotations

from datetime import date

import httpx
import pytest
from app.clients.availability import HttpAvailabilityVerifier
from platform_kit import PermanentError, TransientError


def verifier(status, body=None, transport_error=None):
    requests = []

    def handle(request):
        requests.append(request)
        if transport_error:
            raise transport_error
        return httpx.Response(status, json=body or {}, request=request)

    client = httpx.Client(transport=httpx.MockTransport(handle), base_url="http://property.test")
    return HttpAvailabilityVerifier(
        "http://property.test",
        "secret",
        client=client,
        service_token=lambda: "service-token",
    ), requests


def test_query_uses_the_service_token_and_exclusive_date_bounds():
    client, requests = verifier(200, {"data": {"is_available": True}})

    assert client.is_available("property-1", date(2026, 12, 1), date(2026, 12, 4))

    assert requests[0].headers["Authorization"] == "Bearer service-token"
    assert requests[0].read() == (
        b'{"action":"QUERY","property_id":"property-1","start_date":"2026-12-01","end_date":"2026-12-04"}'
    )


def test_missing_property_is_not_available():
    client, _ = verifier(404)

    assert not client.is_available("property-1", date(2026, 12, 1), date(2026, 12, 4))


@pytest.mark.parametrize("status", [429, 500, 503])
def test_transient_property_service_errors_are_retried(status):
    client, _ = verifier(status)

    with pytest.raises(TransientError):
        client.is_available("property-1", date(2026, 12, 1), date(2026, 12, 4))


@pytest.mark.parametrize("body", [{}, {"data": {"is_available": "yes"}}])
def test_invalid_availability_responses_fail_explicitly(body):
    client, _ = verifier(200, body)

    with pytest.raises(PermanentError):
        client.is_available("property-1", date(2026, 12, 1), date(2026, 12, 4))


def test_transport_errors_are_transient():
    error = httpx.ConnectError("unavailable")
    client, _ = verifier(200, transport_error=error)

    with pytest.raises(TransientError):
        client.is_available("property-1", date(2026, 12, 1), date(2026, 12, 4))
