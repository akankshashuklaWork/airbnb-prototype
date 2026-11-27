"""US-06 against a REAL MySQL: saving is idempotent under concurrency and every real change writes exactly one
property.saved outbox row in the same transaction. Skipped when MySQL is not reachable.

    .venv/bin/python -m pytest services/property-service/tests/test_saved_mysql.py -v
"""
from __future__ import annotations

import json
import time
import uuid
from collections import Counter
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
HOST = f"host-sv-{uuid.uuid4().hex[:6]}"


def auth(sub, role):
    now = int(time.time())
    return {"Authorization": "Bearer " + jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600},
                                                    SETTINGS.jwt_secret, algorithm="HS256")}


def sql(query, params=()):
    s = SETTINGS
    conn = pymysql.connect(host=s.mysql_host, port=s.mysql_port, user=s.mysql_user, password=s.mysql_password,
                           database=PROPERTY_DB_NAME, cursorclass=pymysql.cursors.DictCursor, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()
    finally:
        conn.close()


@pytest.fixture(scope="module")
def client():
    repo = MySQLPropertyRepository(SETTINGS)
    try:
        repo.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable: {exc}")
    return TestClient(create_property_app(repo, SETTINGS), raise_server_exceptions=False)


@pytest.fixture
def pid(client):
    body = {"title": "Save me", "description": "d", "property_type": "LOFT", "address_line": "1 St", "city": "San Jose",
            "state": "CA", "capacity": 2, "bedrooms": 1, "bathrooms": 1, "nightly_price": 120}
    r = client.post("/properties/create", json=body, headers=auth(HOST, "host"))
    assert r.status_code == 201, r.text
    return r.json()["data"]["property_id"]


def saved_events(pid, guest):
    rows = sql("SELECT envelope FROM outbox_events WHERE topic = 'property.saved' AND msg_key = %s ORDER BY id", (pid,))
    return [e for e in (json.loads(r["envelope"]) for r in rows) if e["payload"]["guest_id"] == guest]


def save(client, pid, guest, action="save"):
    return client.post("/properties/save", json={"property_id": pid, "action": action}, headers=auth(guest, "guest"))


def test_ten_identical_clicks_at_once_save_once_and_write_one_event(client, pid):
    guest = f"guest-{uuid.uuid4().hex[:8]}"
    with ThreadPoolExecutor(max_workers=10) as pool:
        codes = Counter(r.status_code for r in pool.map(lambda _: save(client, pid, guest), range(10)))
    assert codes == {200: 10}
    assert len(sql("SELECT 1 FROM saved_properties WHERE guest_id = %s AND property_id = %s", (guest, pid))) == 1
    events = saved_events(pid, guest)
    assert len(events) == 1 and events[0]["payload"]["action"] == "saved"
    validate_envelope(events[0], "property.saved")


def test_toggling_writes_one_event_per_change_with_distinct_keys_and_matching_net_count(client, pid):
    guest = f"guest-{uuid.uuid4().hex[:8]}"
    for action in ("save", "save", "unsave", "unsave", "save"):  # 3 real changes
        assert save(client, pid, guest, action).status_code == 200
    events = saved_events(pid, guest)
    assert [e["payload"]["action"] for e in events] == ["saved", "unsaved", "saved"]
    assert len({e["idempotency_key"] for e in events}) == 3
    net = sum(1 if e["payload"]["action"] == "saved" else -1 for e in events)
    assert net == len(sql("SELECT 1 FROM saved_properties WHERE guest_id = %s AND property_id = %s", (guest, pid)))


def test_saved_list_and_search_flag_read_the_same_table(client, pid):
    guest = f"guest-{uuid.uuid4().hex[:8]}"
    save(client, pid, guest)
    listed = client.post("/properties/saved", json={}, headers=auth(guest, "guest")).json()
    assert [p["property_id"] for p in listed["data"]] == [pid] and listed["page"]["total"] == 1
    search = {"city": "San Jose", "page_size": 50}
    rows = client.post("/properties/search", json=search, headers=auth(guest, "guest")).json()["data"]
    assert all(r["saved"] == (r["property_id"] == pid) for r in rows)


def test_deleted_listing_drops_out_of_the_saved_list(client, pid):
    guest = f"guest-{uuid.uuid4().hex[:8]}"
    save(client, pid, guest)
    client.post("/properties/delete", json={"property_id": pid}, headers=auth(HOST, "host"))
    assert client.post("/properties/saved", json={}, headers=auth(guest, "guest")).json()["page"]["total"] == 0
