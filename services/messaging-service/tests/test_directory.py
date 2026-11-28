import json

import httpx
import pytest
from api_contract import ApiError
from app.directory import Directory
from app.main import Settings
from app.models import OpenThread
from app.security import Caller


@pytest.fixture
def lookup(monkeypatch):
    calls = []
    payloads = {
        "/hosts/get": {"host_id": "host-one"},
        "/guests/get": {"guest_id": "guest-one"},
        "/properties/get": {"host_id": "host-one"},
        "/bookings/get": {"guest_id": "guest-one", "host_id": "host-one", "property_id": "property-one"},
    }

    def post(url, **kwargs):
        path = httpx.URL(url).path
        calls.append((path, kwargs))
        result = payloads[path]
        if isinstance(result, Exception):
            raise result
        if isinstance(result, int):
            return httpx.Response(result, json={}, request=httpx.Request("POST", url))
        return httpx.Response(200, json={"data": result}, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", post)
    return Directory(Settings()), payloads, calls


def test_property_and_reservation_belong_to_the_conversation(lookup):
    directory, _, calls = lookup
    body = OpenThread(participant_id="host-one", reservation_id="reservation-one")
    assert directory.verify(Caller("guest-one", "guest"), body, "Bearer token", "trace-one") == "property-one"
    assert [call[0] for call in calls] == ["/hosts/get", "/bookings/get", "/properties/get"]
    assert all(call[1]["headers"] == {"Authorization": "Bearer token", "X-Trace-Id": "trace-one"} for call in calls)


def test_host_can_look_up_guest_public_profile(lookup):
    directory, _, calls = lookup
    assert directory.verify(Caller("host-one", "host"), OpenThread(participant_id="guest-one"), "Bearer token", "t") is None
    assert calls[0][0] == "/guests/get"


@pytest.mark.parametrize("field,value", [("host_id", "host-other"), ("guest_id", "guest-other")])
def test_reservation_participants_must_match(lookup, field, value):
    directory, payloads, _ = lookup
    payloads["/bookings/get"][field] = value
    with pytest.raises(ApiError) as failure:
        directory.verify(Caller("guest-one", "guest"), OpenThread(participant_id="host-one", reservation_id="r"), "x", "t")
    assert failure.value.status_code == 403


def test_property_host_must_match(lookup):
    directory, payloads, _ = lookup
    payloads["/properties/get"]["host_id"] = "host-other"
    with pytest.raises(ApiError) as failure:
        directory.verify(Caller("guest-one", "guest"), OpenThread(participant_id="host-one", property_id="p"), "x", "t")
    assert failure.value.status_code == 403


def test_property_and_reservation_must_match(lookup):
    directory, _, _ = lookup
    with pytest.raises(ApiError) as failure:
        directory.verify(
            Caller("guest-one", "guest"),
            OpenThread(participant_id="host-one", property_id="property-other", reservation_id="r"),
            "x",
            "t",
        )
    assert failure.value.status_code == 422


@pytest.mark.parametrize(
    "result,status,code",
    [
        (404, 404, "HOST_NOT_FOUND"),
        (403, 403, "FORBIDDEN"),
        (500, 503, "DEPENDENCY_UNAVAILABLE"),
        (httpx.ConnectError("down"), 503, "DEPENDENCY_UNAVAILABLE"),
        (httpx.ReadTimeout("slow"), 504, "DEPENDENCY_TIMEOUT"),
        ([], 503, "DEPENDENCY_UNAVAILABLE"),
    ],
)
def test_lookup_failures_are_mapped_without_leaking_upstream_details(lookup, result, status, code):
    directory, payloads, _ = lookup
    payloads["/hosts/get"] = result
    with pytest.raises(ApiError) as failure:
        directory.verify(Caller("guest-one", "guest"), OpenThread(participant_id="host-one"), "x", "t")
    assert failure.value.status_code == status
    assert failure.value.code == code


def test_wrong_account_identity_is_not_accepted(lookup):
    directory, payloads, _ = lookup
    payloads["/hosts/get"] = {"host_id": "host-other"}
    with pytest.raises(ApiError) as failure:
        directory.verify(Caller("guest-one", "guest"), OpenThread(participant_id="host-one"), "x", "t")
    assert failure.value.status_code == 503


@pytest.mark.parametrize("payload", [[], None, 7, "private-upstream-diagnostic"])
def test_nonobject_upstream_envelope_is_a_safe_dependency_error(monkeypatch, payload):
    monkeypatch.setattr(
        httpx,
        "post",
        lambda url, **kwargs: httpx.Response(200, content=json.dumps(payload), request=httpx.Request("POST", url)),
    )
    with pytest.raises(ApiError) as failure:
        Directory(Settings()).verify(Caller("guest-one", "guest"), OpenThread(participant_id="host-one"), "x", "t")
    assert failure.value.status_code == 503
    assert failure.value.code == "DEPENDENCY_UNAVAILABLE"
    assert "private-upstream-diagnostic" not in failure.value.message
