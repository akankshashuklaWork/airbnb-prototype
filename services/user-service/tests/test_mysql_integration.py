"""US-01 integration tests against a REAL MySQL (docker compose up -d mysql; host port 3307).

Skipped automatically when MySQL is not reachable. Each test uses unique emails/names (a per-run tag), so it does
not depend on, or disturb, other rows. Run from the repo root:
    .venv/bin/python -m pytest services/user-service/tests/test_mysql_integration.py -v
"""
from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("pymysql")

from api_contract import ApiError  # noqa: E402
from app.config import Settings, load_settings  # noqa: E402
from app.domain.security import issue_token  # noqa: E402
from app.main import create_user_app  # noqa: E402
from app.models.guest import GuestCreate  # noqa: E402
from app.repository.base import RepositoryUnavailable  # noqa: E402
from app.repository.mysql import MySQLUserRepository  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

TAG = uuid.uuid4().hex[:8]
SETTINGS = Settings(
    **{**load_settings().__dict__, "jwt_secret": "integration-secret-0123456789-abcdefgh", "bcrypt_rounds": 4}
)


@pytest.fixture(scope="module")
def repo():
    r = MySQLUserRepository(SETTINGS)
    try:
        r.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable on {SETTINGS.mysql_host}:{SETTINGS.mysql_port}: {exc}")
    return r


@pytest.fixture
def client(repo):
    return TestClient(create_user_app(repo, SETTINGS), raise_server_exceptions=False)


def body(name="a", **extra):
    return {"first_name": f"{TAG}{name}", "last_name": "Rao", "email": f"{name}-{uuid.uuid4().hex[:6]}@{TAG}.test",
            "password": "s3cret-pass", **extra}


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def sign_up(client, name="a", **extra):
    payload = body(name, **extra)
    guest = client.post("/guests/create", json=payload)
    assert guest.status_code == 201, guest.text
    token = client.post("/auth/login", json={"email": payload["email"], "password": payload["password"], "role": "guest"})
    return guest.json()["data"], payload, token.json()["data"]["token"]


def test_register_login_get_roundtrip_with_json_preferences(client):
    prefs = {"amenities": ["kitchen"]}
    guest, payload, token = sign_up(client, phone="+14085550100", location="San Jose, CA", preferences=prefs)
    got = client.post("/guests/get", json={"guest_id": guest["guest_id"]}, headers=auth(token)).json()["data"]
    assert got["email"] == payload["email"] and got["preferences"] == {"amenities": ["kitchen"]}
    assert got["saved_properties_count"] == 0 and got["profile_created_datetime"].endswith("Z")


def test_ten_parallel_creates_of_one_email_give_exactly_one_success(repo):
    from app.domain.users import UserService

    service = UserService(repo, SETTINGS)
    payload = body("race")

    def attempt(_):
        try:
            service.register_guest(GuestCreate(**payload))
            return "ok"
        except ApiError as exc:
            return exc.code

    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(attempt, range(10)))
    assert results.count("ok") == 1 and results.count("DUPLICATE_EMAIL") == 9


def test_failed_duplicate_leaves_no_orphan_rows(client, repo):
    _, payload, _ = sign_up(client)
    assert client.post("/guests/create", json=payload).status_code == 409
    conn = repo._connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS n FROM guests WHERE email=%s", (payload["email"],))
            guests = cur.fetchone()["n"]
            cur.execute("SELECT COUNT(*) AS n FROM credentials WHERE email=%s", (payload["email"],))
            creds = cur.fetchone()["n"]
    finally:
        conn.close()
    assert guests == 1 and creds == 1


def test_update_persists_and_null_clears(client):
    guest, _, token = sign_up(client, location="Austin, TX")
    r = client.post("/guests/update", json={"guest_id": guest["guest_id"], "first_name": "Renamed", "location": None},
                    headers=auth(token))
    assert r.status_code == 200 and r.json()["data"]["first_name"] == "Renamed" and r.json()["data"]["location"] is None
    again = client.post("/guests/get", json={"guest_id": guest["guest_id"]}, headers=auth(token)).json()["data"]
    assert again["first_name"] == "Renamed" and again["location"] is None


def test_delete_blocks_login_frees_email_and_hides_from_get(client):
    guest, payload, token = sign_up(client)
    assert client.post("/guests/delete", json={"guest_id": guest["guest_id"]}, headers=auth(token)).status_code == 200
    login = client.post("/auth/login", json={"email": payload["email"], "password": payload["password"], "role": "guest"})
    assert login.status_code == 401
    assert client.post("/guests/get", json={"guest_id": guest["guest_id"]}, headers=auth(token)).status_code == 404
    assert client.post("/guests/create", json=payload).status_code == 201  # the email is reusable
    again = client.post("/guests/delete", json={"guest_id": guest["guest_id"]}, headers=auth(token))
    assert again.status_code == 404


def test_search_prefix_filters_paging_and_wildcard_escaping(client):
    host = issue_token(SETTINGS, "host-1", "host")
    for name, loc in (("s1", f"{TAG}_Town"), ("s2", f"{TAG}XTown"), ("s3", "Elsewhere")):
        payload = body(name, location=loc)
        assert client.post("/guests/create", json=payload).status_code == 201

    def search(**kw):
        return client.post("/guests/search", json=kw, headers=auth(host)).json()

    assert search(q=TAG)["page"]["total"] >= 3  # first-name prefix is the tag
    exact = search(q=TAG, location=f"{TAG}_")  # '_' must be literal, not "any one character"
    assert [g["location"] for g in exact["data"]] == [f"{TAG}_Town"]
    assert search(q=TAG, location="%")["page"]["total"] == 0  # '%' must be literal too
    page = search(q=TAG, page=1, page_size=2)
    assert len(page["data"]) == 2 and page["page"]["total"] >= 3
    assert all(set(g) == {"guest_id", "first_name", "last_name", "location", "profile_photo_url"} for g in page["data"])


def test_unreachable_database_is_503_not_a_crash():
    dead = Settings(**{**SETTINGS.__dict__, "mysql_port": 1})
    client = TestClient(create_user_app(MySQLUserRepository(dead), SETTINGS), raise_server_exceptions=False)
    r = client.post("/guests/create", json=body())
    assert r.status_code == 503 and r.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert client.get("/ready").status_code == 503
