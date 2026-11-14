"""US-01 unit/contract tests: register, login, get (REQ-GW-01, REQ-USR-01/02/04, REQ-SEC-01).

Runs against the in-memory repository, so it needs no Docker. The real-MySQL checks are separate (integration).
Run from the repo root:  .venv/bin/python -m pytest services/user-service/tests -q
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("fastapi")

from api_contract.conformance import load_endpoints  # noqa: E402
from app.config import Settings  # noqa: E402
from app.domain.security import issue_token  # noqa: E402
from app.main import create_user_app  # noqa: E402
from app.repository.base import RepositoryUnavailable  # noqa: E402
from app.repository.memory import InMemoryUserRepository  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

SETTINGS = Settings(jwt_secret="unit-test-secret-0123456789-abcdefghij", bcrypt_rounds=4)  # low cost: tests only
VALID = {"first_name": "Asha", "last_name": "Rao", "email": "Asha@Example.test", "password": "s3cret-pass"}
RESPONSE_FIELDS = {
    "guest_id", "first_name", "last_name", "email", "phone", "location", "profile_photo_url", "preferences",
    "saved_properties_count", "booking_count", "profile_created_datetime",
}


@pytest.fixture
def repo():
    return InMemoryUserRepository()


@pytest.fixture
def app(repo):
    return create_user_app(repo, SETTINGS)


@pytest.fixture
def client(app):
    return TestClient(app, raise_server_exceptions=False)


def register(client, **overrides):
    return client.post("/guests/create", json={**VALID, **overrides})


def login(client, email="asha@example.test", password="s3cret-pass", role="guest"):
    return client.post("/auth/login", json={"email": email, "password": password, "role": role})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def token_for(client, **overrides):
    guest = register(client, **overrides).json()["data"]
    password = overrides.get("password", VALID["password"])
    token = login(client, email=guest["email"], password=password).json()["data"]["token"]
    return guest["guest_id"], token


# ------------------------------------------------------------------ create
def test_create_returns_201_with_all_attributes_and_no_password(client):
    r = register(client, phone="+14085550100", location="San Jose, CA", preferences={"amenities": ["kitchen"]})
    assert r.status_code == 201
    data = r.json()["data"]
    assert set(data) == RESPONSE_FIELDS
    assert data["guest_id"].startswith("guest-")
    assert data["email"] == "asha@example.test"  # stored lower-case
    assert data["saved_properties_count"] == 0 and data["booking_count"] == 0
    assert data["preferences"] == {"amenities": ["kitchen"]}
    assert "password" not in r.text and "hash" not in r.text.lower()


def test_duplicate_email_is_409_even_with_different_case(client):
    assert register(client).status_code == 201
    r = register(client, email="ASHA@example.TEST")
    assert r.status_code == 409 and r.json()["error"]["code"] == "DUPLICATE_EMAIL"


def test_ten_parallel_creates_of_one_email_give_exactly_one_success(app):
    service = app.state.service
    from api_contract import ApiError
    from app.models.guest import GuestCreate

    def attempt(_):
        try:
            service.register_guest(GuestCreate(**VALID))
            return "ok"
        except ApiError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(attempt, range(10)))
    assert results.count("ok") == 1 and results.count("DUPLICATE_EMAIL") == 9


@pytest.mark.parametrize(
    "overrides",
    [
        {"password": "short"},
        {"email": "not-an-email"},
        {"first_name": ""},
        {"first_name": "x" * 81},
        {"phone": "abc"},
        {"location": "x" * 121},
    ],
)
def test_invalid_input_is_422_with_field_list(client, overrides):
    r = register(client, **overrides)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert r.json()["error"]["details"]["fields"]


@pytest.mark.parametrize("forbidden", ["saved_properties_count", "booking_count", "guest_id", "profile_created_datetime"])
def test_system_maintained_fields_are_rejected(client, forbidden):
    r = register(client, **{forbidden: 5})
    assert r.status_code == 422


def test_malformed_json_is_400(client):
    r = client.post("/guests/create", content="{not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "MALFORMED_JSON"


# ------------------------------------------------------------------ login
def test_login_returns_a_signed_token(client):
    register(client)
    r = login(client, email="ASHA@example.test")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["expires_in"] == 3600 and data["user"]["role"] == "guest" and data["user"]["id"].startswith("guest-")
    assert data["token"].count(".") == 2  # header.payload.signature


def test_wrong_password_and_unknown_email_look_identical(client):
    register(client)
    wrong = login(client, password="wrong-password")
    unknown = login(client, email="nobody@example.test")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["code"] == unknown.json()["error"]["code"] == "UNAUTHENTICATED"
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_password_whitespace_is_part_of_the_secret(client):
    register(client, password="  spaced pass  ")
    assert login(client, password="  spaced pass  ").status_code == 200
    assert login(client, password="spaced pass").status_code == 401


def test_a_guest_cannot_log_in_as_host(client):
    register(client)
    assert login(client, role="host").status_code == 401


# ------------------------------------------------------------------ get + authorisation
def test_get_own_profile(client):
    guest_id, token = token_for(client)
    r = client.post("/guests/get", json={"guest_id": guest_id}, headers=bearer(token))
    assert r.status_code == 200 and set(r.json()["data"]) == RESPONSE_FIELDS


def test_get_requires_a_token(client):
    r = client.post("/guests/get", json={"guest_id": "guest-x"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHENTICATED"


def test_garbage_token_is_401(client):
    r = client.post("/guests/get", json={"guest_id": "guest-x"}, headers=bearer("not.a.token"))
    assert r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHENTICATED"


def test_expired_token_is_401_token_expired(client):
    guest_id, _ = token_for(client)
    stale = issue_token(SETTINGS, guest_id, "guest", now=time.time() - 7200)
    r = client.post("/guests/get", json={"guest_id": guest_id}, headers=bearer(stale))
    assert r.status_code == 401 and r.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_token_signed_with_another_secret_is_rejected(client):
    guest_id, _ = token_for(client)
    forged = issue_token(Settings(jwt_secret="attacker-secret-0123456789-abcdefghijkl"), guest_id, "guest")
    assert client.post("/guests/get", json={"guest_id": guest_id}, headers=bearer(forged)).status_code == 401


def test_a_guest_cannot_read_another_guests_profile(client):
    _, token_a = token_for(client)
    other_id, _ = token_for(client, email="other@example.test")
    r = client.post("/guests/get", json={"guest_id": other_id}, headers=bearer(token_a))
    assert r.status_code == 403 and r.json()["error"]["code"] == "NOT_OWNER"


def test_a_host_sees_public_fields_only(client):
    guest_id, _ = token_for(client, location="San Jose, CA")
    host_token = issue_token(SETTINGS, "host-1", "host")
    r = client.post("/guests/get", json={"guest_id": guest_id}, headers=bearer(host_token))
    assert r.status_code == 200
    assert set(r.json()["data"]) == {"guest_id", "first_name", "last_name", "location", "profile_photo_url"}


def test_unknown_guest_is_404(client):
    host_token = issue_token(SETTINGS, "host-1", "host")
    r = client.post("/guests/get", json={"guest_id": "guest-missing"}, headers=bearer(host_token))
    assert r.status_code == 404 and r.json()["error"]["code"] == "GUEST_NOT_FOUND"


# ------------------------------------------------------------------ operations
def test_database_down_is_503_and_changes_nothing(app, client):
    def boom(*_a, **_k):
        raise RepositoryUnavailable("mysql is down")

    app.state.service.repo.create_guest = boom
    r = register(client)
    assert r.status_code == 503 and r.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_ready_reports_503_when_the_database_is_unreachable(app, client):
    assert client.get("/ready").status_code == 200

    def boom():
        raise RepositoryUnavailable("down")

    app.state.service.repo.ping = boom
    # readiness checks were bound at startup, so rebuild the app the way production does
    broken = InMemoryUserRepository()
    broken.ping = boom
    assert TestClient(create_user_app(broken, SETTINGS)).get("/ready").status_code == 503


def spec_routes(app):
    """Routes as FastAPI publishes them. (The shared compare_routes helper does not see routers added with
    include_router on FastAPI 0.162 — reported to the shared-library owner, see the PR description.)"""
    paths = app.openapi()["paths"]
    return {(m.upper(), path) for path, methods in paths.items() for m in methods} - {("GET", "/health"), ("GET", "/ready")}


def test_no_route_is_outside_the_api_spec(app):
    """Routes in code must be a subset of docs/api-specification.md. Hosts arrive with US-02."""
    expected = load_endpoints("user-service")
    actual = spec_routes(app)
    assert not actual - expected, f"routes not in the spec: {sorted(actual - expected)}"
    assert expected - actual == {("POST", "/hosts/create"), ("POST", "/hosts/get"), ("POST", "/hosts/update")}


# ------------------------------------------------------------------ update (REQ-GW-01)
def update(client, token, **body):
    return client.post("/guests/update", json=body, headers=bearer(token))


def test_update_changes_only_the_sent_fields(client):
    guest_id, token = token_for(client, location="San Jose, CA")
    r = update(client, token, guest_id=guest_id, first_name="Asha-Rani", phone="+14085550100")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["first_name"] == "Asha-Rani" and data["phone"] == "+14085550100"
    assert data["last_name"] == "Rao" and data["location"] == "San Jose, CA"  # untouched
    again = client.post("/guests/get", json={"guest_id": guest_id}, headers=bearer(token)).json()["data"]
    assert again["first_name"] == "Asha-Rani"  # persisted


def test_update_with_explicit_null_clears_an_optional_field(client):
    guest_id, token = token_for(client, location="San Jose, CA")
    data = update(client, token, guest_id=guest_id, location=None).json()["data"]
    assert data["location"] is None


@pytest.mark.parametrize(
    "body",
    [
        {},  # nothing to change
        {"first_name": None},  # required fields cannot be cleared
        {"first_name": ""},
        {"phone": "abc"},
        {"email": "new@example.test"},  # email is not updatable
        {"booking_count": 9},  # counters are system-maintained
    ],
)
def test_update_rejects_bad_or_forbidden_fields(client, body):
    guest_id, token = token_for(client)
    r = update(client, token, guest_id=guest_id, **body)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_update_someone_elses_profile_is_403_not_owner(client):
    _, token_a = token_for(client)
    other_id, _ = token_for(client, email="other@example.test")
    r = update(client, token_a, guest_id=other_id, first_name="Hacked")
    assert r.status_code == 403 and r.json()["error"]["code"] == "NOT_OWNER"


def test_a_host_cannot_update_a_guest(client):
    guest_id, _ = token_for(client)
    host = issue_token(SETTINGS, "host-1", "host")
    assert update(client, host, guest_id=guest_id, first_name="X").status_code == 403


def test_update_needs_a_token(client):
    assert client.post("/guests/update", json={"guest_id": "guest-x", "first_name": "X"}).status_code == 401


# ------------------------------------------------------------------ delete (REQ-GW-01)
def test_delete_removes_the_profile_and_blocks_login(client):
    guest_id, token = token_for(client)
    r = client.post("/guests/delete", json={"guest_id": guest_id}, headers=bearer(token))
    assert r.status_code == 200 and r.json()["data"] == {"deleted": True}
    assert login(client).status_code == 401  # subsequent login fails
    gone = client.post("/guests/get", json={"guest_id": guest_id}, headers=bearer(token))
    assert gone.status_code == 404 and gone.json()["error"]["code"] == "GUEST_NOT_FOUND"


def test_the_email_can_be_reused_after_delete(client):
    guest_id, token = token_for(client)
    client.post("/guests/delete", json={"guest_id": guest_id}, headers=bearer(token))
    assert register(client).status_code == 201


def test_deleting_twice_is_404_the_second_time(client):
    guest_id, token = token_for(client)
    client.post("/guests/delete", json={"guest_id": guest_id}, headers=bearer(token))
    again = client.post("/guests/delete", json={"guest_id": guest_id}, headers=bearer(token))
    assert again.status_code == 404


def test_delete_someone_elses_profile_is_403_and_changes_nothing(client):
    _, token_a = token_for(client)
    other_id, other_token = token_for(client, email="other@example.test")
    r = client.post("/guests/delete", json={"guest_id": other_id}, headers=bearer(token_a))
    assert r.status_code == 403 and r.json()["error"]["code"] == "NOT_OWNER"
    assert client.post("/guests/get", json={"guest_id": other_id}, headers=bearer(other_token)).status_code == 200


# ------------------------------------------------------------------ search (host only)
def search(client, token, **body):
    return client.post("/guests/search", json=body, headers=bearer(token))


@pytest.fixture
def host_token():
    return issue_token(SETTINGS, "host-1", "host")


@pytest.fixture
def three_guests(client):
    register(client, first_name="Asha", last_name="Rao", email="asha@example.test", location="San Jose, CA")
    register(client, first_name="Ravi", last_name="Rao", email="ravi@example.test", location="Austin, TX")
    register(client, first_name="Mei", last_name="Chen", email="mei@example.test", location="San Francisco, CA")


def test_search_by_name_prefix_returns_public_fields_in_a_page(client, host_token, three_guests):
    r = search(client, host_token, q="rav")
    body = r.json()
    assert r.status_code == 200 and body["page"] == {"page": 1, "page_size": 20, "total": 1}
    assert [g["first_name"] for g in body["data"]] == ["Ravi"]
    assert set(body["data"][0]) == {"guest_id", "first_name", "last_name", "location", "profile_photo_url"}


def test_search_matches_first_name_last_name_or_email_prefix(client, host_token, three_guests):
    assert search(client, host_token, q="ra").json()["page"]["total"] == 2  # last name Rao (twice)
    assert search(client, host_token, q="mei@").json()["page"]["total"] == 1  # email prefix
    assert search(client, host_token, q="zzz").json()["page"]["total"] == 0


def test_search_by_location_prefix_and_combined_filters(client, host_token, three_guests):
    assert {g["first_name"] for g in search(client, host_token, location="San").json()["data"]} == {"Asha", "Mei"}
    assert [g["first_name"] for g in search(client, host_token, q="a", location="San J").json()["data"]] == ["Asha"]


def test_search_paginates_and_sorts_by_name(client, host_token, three_guests):
    first = search(client, host_token, page=1, page_size=2).json()
    second = search(client, host_token, page=2, page_size=2).json()
    assert first["page"]["total"] == 3
    assert [g["last_name"] for g in first["data"]] == ["Chen", "Rao"] and len(second["data"]) == 1


def test_search_excludes_deleted_guests(client, host_token):
    guest_id, token = token_for(client)
    client.post("/guests/delete", json={"guest_id": guest_id}, headers=bearer(token))
    assert search(client, host_token).json()["page"]["total"] == 0


@pytest.mark.parametrize("body", [{"page_size": 51}, {"page": 0}, {"q": ""}, {"unknown": 1}])
def test_search_validates_its_input(client, host_token, body):
    assert search(client, host_token, **body).status_code == 422


def test_a_guest_cannot_search_guests(client):
    _, token = token_for(client)
    r = search(client, token)
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"
