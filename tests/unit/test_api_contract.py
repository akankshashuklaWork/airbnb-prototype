"""Shared REST conventions (docs/api-specification.md 1): error body, trace ids, validation, health/ready, route conformance.

Skipped automatically if FastAPI is not installed (S0 core has no FastAPI dependency); CI installs it.
"""
from __future__ import annotations

import re

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from api_contract import ApiError, ErrorCode, StrictModel, create_app, ok  # noqa: E402
from api_contract.conformance import compare_routes, load_endpoints  # noqa: E402
from fastapi import Request  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TRACE = re.compile(r"^trace-[A-Za-z0-9-]{8,64}$")


class Thing(StrictModel):
    name: str
    count: int


def make_app(checks=None):
    app = create_app("test-service", readiness_checks=checks)

    @app.post("/things/create")
    def create(body: Thing, request: Request):
        return ok(request, body.model_dump())

    @app.post("/things/get")
    def get_thing():
        raise ApiError.not_found(ErrorCode.PROPERTY_NOT_FOUND, "no such property", {"property_id": "property-x"})

    @app.post("/things/conflict")
    def conflict():
        raise ApiError.conflict(ErrorCode.DATES_UNAVAILABLE, "nights taken", {"conflicting_nights": ["2026-12-03"]})

    @app.post("/things/boom")
    def boom():
        raise RuntimeError("secret internal detail: password=hunter2")

    return app


@pytest.fixture
def client():
    return TestClient(make_app(), raise_server_exceptions=False)


# ------------------------------------------------------------------ success + trace
def test_success_body_has_data_and_trace_id_matching_the_header(client):
    r = client.post("/things/create", json={"name": "a", "count": 2})
    assert r.status_code == 200
    body = r.json()
    assert body["data"] == {"name": "a", "count": 2}
    assert TRACE.match(body["trace_id"]) and body["trace_id"] == r.headers["x-trace-id"]


def test_valid_incoming_trace_id_is_kept_and_echoed(client):
    r = client.get("/health", headers={"X-Trace-Id": "trace-12345678-aaaa"})
    assert r.headers["x-trace-id"] == "trace-12345678-aaaa"


@pytest.mark.parametrize("bad", ["123", "trace-", "trace-short", "x" * 100])
def test_invalid_incoming_trace_id_is_replaced(client, bad):
    r = client.get("/health", headers={"X-Trace-Id": bad})
    assert r.headers["x-trace-id"] != bad and TRACE.match(r.headers["x-trace-id"])


# ------------------------------------------------------------------ error shapes
def test_api_error_body_shape(client):
    r = client.post("/things/get", json={})
    assert r.status_code == 404
    err = r.json()["error"]
    assert err["code"] == "PROPERTY_NOT_FOUND" and err["details"] == {"property_id": "property-x"}
    assert err["trace_id"] == r.headers["x-trace-id"]


def test_conflict_carries_details(client):
    r = client.post("/things/conflict", json={})
    assert r.status_code == 409 and r.json()["error"]["details"]["conflicting_nights"] == ["2026-12-03"]


def test_validation_error_lists_each_field(client):
    r = client.post("/things/create", json={"name": "a", "count": "many"})
    assert r.status_code == 422
    err = r.json()["error"]
    assert err["code"] == "VALIDATION_ERROR"
    assert any(f["field"] == "count" for f in err["details"]["fields"])


def test_unknown_field_is_rejected(client):  # REQ-SEC-03
    r = client.post("/things/create", json={"name": "a", "count": 1, "surprise": True})
    assert r.status_code == 422
    assert any(f["field"] == "surprise" for f in r.json()["error"]["details"]["fields"])


def test_malformed_json_is_400_not_422(client):
    r = client.post("/things/create", content=b"{not json", headers={"content-type": "application/json"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "MALFORMED_JSON"


def test_unknown_route_uses_the_standard_error_body(client):
    r = client.post("/nope", json={})
    assert r.status_code == 404 and r.json()["error"]["code"] == "NOT_FOUND"
    assert r.headers["x-trace-id"]


def test_unhandled_exception_is_500_and_never_leaks_detail(client):
    r = client.post("/things/boom", json={})
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "hunter2" not in r.text and "secret" not in r.text
    assert r.headers["x-trace-id"] == r.json()["error"]["trace_id"]


# ------------------------------------------------------------------ health / ready
def test_health_is_ok(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok", "service": "test-service"}


def test_ready_is_200_when_all_checks_pass():
    c = TestClient(make_app({"mysql": lambda: None, "redis": lambda: True}))
    r = c.get("/ready")
    assert r.status_code == 200 and r.json()["checks"] == {"mysql": "ok", "redis": "ok"}


def test_ready_is_503_when_a_dependency_is_down():
    def mysql_down():
        raise ConnectionError("cannot connect")

    r = TestClient(make_app({"mysql": mysql_down, "redis": lambda: None})).get("/ready")
    assert r.status_code == 503
    body = r.json()
    assert body["status"] == "unavailable" and body["checks"]["mysql"].startswith("unavailable")
    assert body["checks"]["redis"] == "ok"


# ------------------------------------------------------------------ route conformance
def test_every_service_in_endpoints_yaml_loads_and_has_unique_routes():
    for service in ["user-service", "property-service", "booking-service", "messaging-service", "review-service",
                    "analytics-service", "ai-service", "realtime-gateway"]:
        assert load_endpoints(service)


def test_professor_endpoint_counts_are_preserved():
    """The professor lists 40 REST endpoints + 1 WebSocket; our additions must not remove any."""
    professor = {
        "user-service": 8, "property-service": 7, "booking-service": 7, "messaging-service": 5,
        "review-service": 4, "analytics-service": 6, "ai-service": 4,
    }
    ours_marker = {  # endpoints we added to each service (see endpoints.yaml)
        "user-service": 1, "property-service": 2, "booking-service": 5, "messaging-service": 0,
        "review-service": 0, "analytics-service": 3, "ai-service": 8,
    }
    for service, n in professor.items():
        assert len(load_endpoints(service)) == n + ours_marker[service], service


def test_compare_routes_reports_missing_and_extra():
    app = make_app()
    expected = {("POST", "/things/create"), ("POST", "/things/absent")}
    missing, extra = compare_routes(app, expected)
    assert missing == [("POST", "/things/absent")]
    assert ("POST", "/things/get") in extra
    assert not any(path in ("/health", "/ready") for _, path in extra)


def test_routes_added_with_include_router_are_seen():
    """Regression: with FastAPI 0.162.5 include_router adds one wrapper to app.routes, which the helper used to skip.

    The service template tells every service to use include_router, so this is the normal case, not an edge case.
    """
    from api_contract.conformance import app_routes
    from fastapi import APIRouter, WebSocket

    router = APIRouter(prefix="/v1")

    @router.get("/things/{thing_id}")
    def get_thing(thing_id: str):
        return {}

    @router.post("/things", include_in_schema=False)  # OpenAPI would hide this one; the helper must not
    def create_thing():
        return {}

    @router.websocket("/live")
    async def live(ws: WebSocket):
        await ws.close()

    inner = APIRouter(prefix="/inner")

    @inner.delete("/x")
    def delete_x():
        return {}

    router.include_router(inner)  # a router inside a router

    app = create_app("routes-test", readiness_checks={})
    app.include_router(router, prefix="/api")

    @app.get("/direct")
    def direct():
        return {}

    assert app_routes(app) == {
        ("GET", "/api/v1/things/{thing_id}"),
        ("POST", "/api/v1/things"),
        ("WS", "/api/v1/live"),
        ("DELETE", "/api/v1/inner/x"),
        ("GET", "/direct"),
    }


def test_compare_routes_works_for_a_router_based_service():
    from fastapi import APIRouter

    router = APIRouter()

    @router.get("/users/{user_id}")
    def get_user(user_id: str):
        return {}

    app = create_app("routes-test", readiness_checks={})
    app.include_router(router)
    missing, extra = compare_routes(app, {("GET", "/users/{user_id}"), ("POST", "/users")})
    assert missing == [("POST", "/users")]
    assert extra == []


def test_helper_fails_loudly_if_fastapi_changes_its_internals():
    from api_contract import conformance

    class _IncludedRouter:  # stands in for a future FastAPI wrapper that lacks the method we rely on
        pass

    with pytest.raises(RuntimeError, match="include_router"):
        conformance._from_included_router(_IncludedRouter())
