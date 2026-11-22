"""US-02 unit/contract tests: host register, login, get, update (REQ-USR-01, REQ-SEC-01).

Runs against the in-memory repository (no Docker). Real-MySQL checks are in test_mysql_integration.py.
"""
from __future__ import annotations

import pytest

pytest.importorskip("fastapi")

from app.config import Settings  # noqa: E402
from app.domain.security import issue_token  # noqa: E402
from app.main import create_user_app  # noqa: E402
from app.repository.memory import InMemoryUserRepository  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

SETTINGS = Settings(jwt_secret="unit-test-secret-0123456789-abcdefghij", bcrypt_rounds=4)
VALID = {"name": "Dev Patel", "email": "Dev@Example.test", "password": "s3cret-pass"}
OWN_FIELDS = {
    "host_id", "name", "email", "phone", "profile_photo_url", "verification_status", "response_rate", "response_time",
    "host_since", "access_level",
}
PUBLIC_FIELDS = {
    "host_id", "name", "profile_photo_url", "verification_status", "response_rate", "response_time", "host_since",
}


@pytest.fixture
def app():
    return create_user_app(InMemoryUserRepository(), SETTINGS)


@pytest.fixture
def client(app):
    return TestClient(app, raise_server_exceptions=False)


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def register(client, **overrides):
    return client.post("/hosts/create", json={**VALID, **overrides})


def host_token(client, **overrides):
    host = register(client, **overrides).json()["data"]
    password = overrides.get("password", VALID["password"])
    login = client.post("/auth/login", json={"email": host["email"], "password": password, "role": "host"})
    return host["host_id"], login.json()["data"]["token"]


def test_create_returns_201_with_defaults_and_no_password(client):
    r = register(client, phone="+14085550100")
    assert r.status_code == 201
    data = r.json()["data"]
    assert set(data) == OWN_FIELDS and data["host_id"].startswith("host-")
    assert data["email"] == "dev@example.test"
    assert (data["verification_status"], data["access_level"], data["response_rate"], data["response_time"]) == (
        "UNVERIFIED", "BASIC", 0.0, 0,
    )
    assert len(data["host_since"]) == 10  # YYYY-MM-DD
    assert "password" not in r.text and "hash" not in r.text.lower()


def test_duplicate_host_email_is_409_even_with_different_case(client):
    assert register(client).status_code == 201
    r = register(client, email="DEV@example.TEST")
    assert r.status_code == 409 and r.json()["error"]["code"] == "DUPLICATE_EMAIL"


@pytest.mark.parametrize(
    "overrides",
    [{"password": "short"}, {"email": "nope"}, {"name": ""}, {"name": "x" * 161}, {"phone": "abc"},
     {"access_level": "ADMIN"}, {"verification_status": "VERIFIED"}],
)
def test_invalid_or_privileged_input_is_422(client, overrides):
    r = register(client, **overrides)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_a_host_can_log_in_but_the_same_email_as_guest_cannot(client):
    register(client)
    ok = client.post("/auth/login", json={"email": "dev@example.test", "password": "s3cret-pass", "role": "host"})
    as_guest = client.post("/auth/login", json={"email": "dev@example.test", "password": "s3cret-pass", "role": "guest"})
    assert ok.status_code == 200 and ok.json()["data"]["user"]["id"].startswith("host-")
    assert as_guest.status_code == 401


def test_the_same_email_may_be_both_a_guest_and_a_host(client):
    assert client.post("/guests/create", json={"first_name": "Dev", "last_name": "Patel", **{
        k: VALID[k] for k in ("email", "password")}}).status_code == 201
    assert register(client).status_code == 201


def test_host_sees_their_own_full_profile(client):
    host_id, token = host_token(client)
    r = client.post("/hosts/get", json={"host_id": host_id}, headers=bearer(token))
    assert r.status_code == 200 and set(r.json()["data"]) == OWN_FIELDS


def test_a_guest_or_another_host_sees_only_public_fields(client):
    host_id, _ = host_token(client)
    _, other = host_token(client, email="other@example.test")
    guest = issue_token(SETTINGS, "guest-1", "guest")
    for token in (other, guest):
        r = client.post("/hosts/get", json={"host_id": host_id}, headers=bearer(token))
        assert r.status_code == 200 and set(r.json()["data"]) == PUBLIC_FIELDS


def test_get_needs_a_token_and_unknown_host_is_404(client):
    assert client.post("/hosts/get", json={"host_id": "host-x"}).status_code == 401
    token = issue_token(SETTINGS, "guest-1", "guest")
    r = client.post("/hosts/get", json={"host_id": "host-missing"}, headers=bearer(token))
    assert r.status_code == 404 and r.json()["error"]["code"] == "HOST_NOT_FOUND"


def test_update_changes_only_the_sent_fields_and_null_clears(client):
    host_id, token = host_token(client, phone="+14085550100")
    r = client.post("/hosts/update", json={"host_id": host_id, "name": "Dev P.", "phone": None}, headers=bearer(token))
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["name"] == "Dev P." and data["phone"] is None and data["email"] == "dev@example.test"
    again = client.post("/hosts/get", json={"host_id": host_id}, headers=bearer(token)).json()["data"]
    assert again["name"] == "Dev P."  # persisted


@pytest.mark.parametrize(
    "body",
    [{}, {"name": None}, {"name": ""}, {"phone": "abc"}, {"email": "new@example.test"}, {"access_level": "ADMIN"},
     {"response_rate": 100}, {"verification_status": "VERIFIED"}],
)
def test_update_rejects_bad_or_forbidden_fields(client, body):
    host_id, token = host_token(client)
    r = client.post("/hosts/update", json={"host_id": host_id, **body}, headers=bearer(token))
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_update_someone_elses_profile_is_403_not_owner(client):
    host_id, _ = host_token(client)
    _, other = host_token(client, email="other@example.test")
    r = client.post("/hosts/update", json={"host_id": host_id, "name": "Hacked"}, headers=bearer(other))
    assert r.status_code == 403 and r.json()["error"]["code"] == "NOT_OWNER"


def test_a_guest_cannot_update_a_host_and_unknown_host_is_404(client):
    host_id, token = host_token(client)
    guest = issue_token(SETTINGS, "guest-1", "guest")
    assert client.post("/hosts/update", json={"host_id": host_id, "name": "X"}, headers=bearer(guest)).status_code == 403
    gone = issue_token(SETTINGS, "host-missing", "host")
    r = client.post("/hosts/update", json={"host_id": "host-missing", "name": "X"}, headers=bearer(gone))
    assert r.status_code == 404 and r.json()["error"]["code"] == "HOST_NOT_FOUND"
