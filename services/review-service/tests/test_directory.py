import json

import httpx
import pytest
from api_contract import ApiError
from app.directory import Directory
from app.main import Settings
from helpers import create

STAY = {
    "reservation_id": "reservation-one",
    "property_id": "property-one",
    "guest_id": "guest-one",
    "host_id": "host-one",
    "check_out": "2026-01-01",
    "status": "CONFIRMED",
}


@pytest.fixture
def lookup(monkeypatch):
    responses = {
        "/bookings/get": dict(STAY),
        "/properties/get": {"property_id": "property-one", "host_id": "host-one"},
    }
    calls = []

    def post(url, **kwargs):
        calls.append((url, kwargs))
        result = responses[httpx.URL(url).path]
        if isinstance(result, Exception):
            raise result
        status = result if isinstance(result, int) else 200
        payload = {"data": result} if not isinstance(result, int) else {"error": {"message": "private details"}}
        return httpx.Response(status, json=payload, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    return Directory(Settings()), responses, calls


def test_original_guest_jwt_trace_and_timeout_are_forwarded(lookup):
    directory, _, calls = lookup
    result = directory.reservation("reservation-one", "Bearer original-guest-token", "trace-original")
    assert result["check_out"].isoformat() == "2026-01-01"
    url, request = calls[0]
    assert url == "http://127.0.0.1:8003/bookings/get"
    assert request == {
        "json": {"reservation_id": "reservation-one"},
        "timeout": 3,
        "headers": {"Authorization": "Bearer original-guest-token", "X-Trace-Id": "trace-original"},
    }
    directory.property("property-one", None, "trace-public")
    assert calls[-1][1]["headers"] == {"X-Trace-Id": "trace-public"}


@pytest.mark.parametrize(
    "result,status,code",
    [
        (404, 404, "RESERVATION_NOT_FOUND"),
        (403, 403, "NOT_OWNER"),
        (401, 401, "UNAUTHENTICATED"),
        (500, 503, "DEPENDENCY_UNAVAILABLE"),
        (httpx.ConnectError("private transport details"), 503, "DEPENDENCY_UNAVAILABLE"),
        (httpx.ReadTimeout("private timeout details"), 504, "DEPENDENCY_TIMEOUT"),
        ([], 503, "DEPENDENCY_UNAVAILABLE"),
    ],
)
def test_upstream_failure_cannot_insert_review(api, lookup, result, status, code):
    client, store, stub = api
    directory, responses, _ = lookup
    stub.reservation = directory.reservation
    responses["/bookings/get"] = result
    response = create(client)
    assert response.status_code == status and response.json()["error"]["code"] == code
    assert "private" not in response.text
    assert store.reviews.count_documents({}) == 0


@pytest.mark.parametrize("status", ["PENDING", "DECLINED", "REJECTED", "CANCELLED", "EXPIRED"])
def test_all_valid_nonconfirmed_booking_states_are_ineligible(api, lookup, status):
    client, store, stub = api
    directory, responses, _ = lookup
    stub.reservation = directory.reservation
    responses["/bookings/get"]["status"] = status
    response = create(client)
    assert response.status_code == 422 and response.json()["error"]["code"] == "STAY_NOT_COMPLETED"
    assert store.reviews.count_documents({}) == 0


@pytest.mark.parametrize(
    "patch",
    [
        {"reservation_id": "reservation-other"},
        {"property_id": None},
        {"property_id": ""},
        {"guest_id": "host-one"},
        {"guest_id": 1},
        {"host_id": "guest-one"},
        {"check_out": "2026-99-99"},
        {"check_out": "2026-01-01T00:00:00Z"},
        {"check_out": 0},
        {"status": "COMPLETED"},
        {"status": None},
    ],
)
def test_malformed_booking_identity_dates_and_status_are_dependency_errors(api, lookup, patch):
    client, store, stub = api
    directory, responses, _ = lookup
    stub.reservation = directory.reservation
    responses["/bookings/get"].update(patch)
    response = create(client)
    assert response.status_code == 503 and response.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
    assert store.reviews.count_documents({}) == 0


@pytest.mark.parametrize("payload", [[], None, 7, "private-upstream-diagnostic", {"data": None}, {}])
def test_malformed_upstream_envelopes_are_safe(monkeypatch, payload):
    monkeypatch.setattr(
        httpx,
        "post",
        lambda url, **kwargs: httpx.Response(
            200,
            content=json.dumps(payload),
            request=httpx.Request("POST", url),
        ),
    )
    with pytest.raises(ApiError) as failure:
        Directory(Settings()).reservation("reservation-one", "Bearer token", "trace-one")
    assert failure.value.status_code == 503 and failure.value.code == "DEPENDENCY_UNAVAILABLE"
    assert "private" not in failure.value.message


@pytest.mark.parametrize(
    "result",
    [
        {"property_id": "property-other", "host_id": "host-one"},
        {"property_id": "property-one", "host_id": "guest-one"},
        {"property_id": "property-one"},
    ],
)
def test_malformed_property_identity_is_rejected(lookup, result):
    directory, responses, _ = lookup
    responses["/properties/get"] = result
    with pytest.raises(ApiError) as failure:
        directory.property("property-one", "Bearer host-token", "trace-one")
    assert failure.value.status_code == 503


def test_missing_property_maps_specific_not_found(lookup):
    directory, responses, _ = lookup
    responses["/properties/get"] = 404
    with pytest.raises(ApiError) as failure:
        directory.property("property-one", None, "trace-one")
    assert failure.value.status_code == 404 and failure.value.code == "PROPERTY_NOT_FOUND"
