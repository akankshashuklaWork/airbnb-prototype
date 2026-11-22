"""US-11 part 3 integration tests against a REAL MySQL (docker compose up -d mysql; host port 3307).

Skipped automatically when MySQL is not reachable. Each test creates its own listings, so it does not depend on, or
disturb, other rows. Run from the repo root:
    .venv/bin/python -m pytest services/property-service/tests/test_mysql_integration.py -v
"""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor

import jwt
import pymysql
import pytest
from app.config import PROPERTY_DB_NAME, Settings, load_settings
from app.main import create_property_app
from app.repository.base import RepositoryUnavailable
from app.repository.mysql import MySQLPropertyRepository
from event_contracts import validate_envelope
from fastapi.testclient import TestClient

SETTINGS = Settings(**{**load_settings().__dict__, "jwt_secret": "integration-secret-0123456789-abcdefgh"})
HOST = f"host-it-{int(time.time())}"


@pytest.fixture(scope="module")
def repo():
    r = MySQLPropertyRepository(SETTINGS)
    try:
        r.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable on {SETTINGS.mysql_host}:{SETTINGS.mysql_port}: {exc}")
    return r


@pytest.fixture
def client(repo):
    return TestClient(create_property_app(repo, SETTINGS), raise_server_exceptions=False)


def auth(sub=HOST, role="host"):
    now = int(time.time())
    return {"Authorization": "Bearer " + jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600},
                                                    SETTINGS.jwt_secret, algorithm="HS256")}


def sql(query, params=()):
    """Read the database directly, independently of the repository under test."""
    s = SETTINGS
    conn = pymysql.connect(host=s.mysql_host, port=s.mysql_port, user=s.mysql_user, password=s.mysql_password,
                           database=PROPERTY_DB_NAME, cursorclass=pymysql.cursors.DictCursor)
    try:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()
    finally:
        conn.close()


def create(client, **extra):
    body = {"title": "IT loft", "description": "Integration test", "property_type": "LOFT", "address_line": "1 Main St",
            "city": "San Jose", "state": "CA", "capacity": 2, "bedrooms": 1, "bathrooms": 1.5, "nightly_price": 180.25,
            "cleaning_fee": 40, "amenities": ["wifi", "kitchen"], "postal_code": "95113",
            "images": [{"url": f"https://img.example/{c}.jpg", "alt_text": c.upper()} for c in "ab"],
            **extra}
    r = client.post("/properties/create", json=body, headers=auth())
    assert r.status_code == 201, r.text
    return r.json()["data"]


def outbox(pid):
    rows = sql("SELECT topic, msg_key, envelope FROM outbox_events WHERE msg_key = %s ORDER BY id", (pid,))
    return [{**r, "envelope": json.loads(r["envelope"])} for r in rows]


def test_create_round_trips_every_field_and_writes_one_outbox_row(client):
    created = create(client)
    pid = created["property_id"]
    got = client.post("/properties/get", json={"property_id": pid}).json()["data"]
    assert got == created  # what the API returned is exactly what MySQL stored
    assert got["amenities"] == ["kitchen", "wifi"] and [i["alt_text"] for i in got["images"]] == ["A", "B"]
    assert got["nightly_price"] == 180.25 and got["bathrooms"] == 1.5 and got["postal_code"] == "95113"
    events = outbox(pid)
    assert len(events) == 1 and events[0]["topic"] == "property.updated"
    validate_envelope(events[0]["envelope"], "property.updated")


def test_update_changes_children_bumps_version_and_appends_event(client):
    pid = create(client)["property_id"]
    r = client.post("/properties/update", headers=auth(), json={
        "property_id": pid, "expected_row_version": 1, "nightly_price": 99.99, "amenities": ["pool"],
        "images": [{"url": "https://img.example/c.jpg", "alt_text": "C"}], "postal_code": None})
    assert r.status_code == 200, r.text
    row = sql("SELECT nightly_price, row_version, postal_code FROM properties WHERE property_id = %s", (pid,))[0]
    assert float(row["nightly_price"]) == 99.99 and row["row_version"] == 2 and row["postal_code"] is None
    assert sql("SELECT amenity FROM property_amenities WHERE property_id = %s", (pid,)) == [{"amenity": "pool"}]
    assert len(sql("SELECT image_id FROM property_images WHERE property_id = %s", (pid,))) == 1
    keys = [e["envelope"]["idempotency_key"] for e in outbox(pid)]
    assert keys == [f"property.updated-{pid}-v1", f"property.updated-{pid}-v2"]


def test_stale_update_rolls_back_completely(client):
    pid = create(client)["property_id"]
    client.post("/properties/update", headers=auth(), json={"property_id": pid, "title": "first"})
    r = client.post("/properties/update", headers=auth(),
                    json={"property_id": pid, "expected_row_version": 1, "title": "second", "amenities": ["gym"]})
    assert r.status_code == 409 and r.json()["error"]["details"]["current_version"] == 2
    row = sql("SELECT title, row_version FROM properties WHERE property_id = %s", (pid,))[0]
    assert row == {"title": "first", "row_version": 2}
    assert {r["amenity"] for r in sql("SELECT amenity FROM property_amenities WHERE property_id = %s", (pid,))} == {
        "kitchen", "wifi"}  # amenities untouched
    assert len(outbox(pid)) == 2  # create + first update; the rejected update wrote nothing


def test_concurrent_updates_with_same_expected_version_exactly_one_wins(client):
    """Ten edits race with expected_row_version=1. The row lock makes them take turns: one 200, nine 409."""
    pid = create(client)["property_id"]

    def edit(n):
        return client.post("/properties/update", headers=auth(),
                           json={"property_id": pid, "expected_row_version": 1, "title": f"racer {n}"}).status_code

    with ThreadPoolExecutor(max_workers=10) as pool:
        codes = sorted(pool.map(edit, range(10)))
    assert codes == [200] + [409] * 9
    assert sql("SELECT row_version FROM properties WHERE property_id = %s", (pid,))[0]["row_version"] == 2
    assert len(outbox(pid)) == 2


def test_soft_delete_keeps_row_and_hides_it(client):
    pid = create(client)["property_id"]
    assert client.post("/properties/delete", json={"property_id": pid}, headers=auth()).status_code == 200
    assert sql("SELECT status FROM properties WHERE property_id = %s", (pid,)) == [{"status": "DELETED"}]
    assert client.post("/properties/get", json={"property_id": pid}).status_code == 404
    assert outbox(pid)[-1]["envelope"]["payload"]["new"] == {"status": "DELETED"}


def test_database_down_returns_503_and_ready_reports_it():
    down = Settings(**{**SETTINGS.__dict__, "mysql_port": 1})  # nothing listens there
    client = TestClient(create_property_app(MySQLPropertyRepository(down), down), raise_server_exceptions=False)
    r = client.post("/properties/get", json={"property_id": "property-x"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert client.get("/ready").status_code == 503
