"""US-13 against a REAL MySQL: the double-booking proof (core challenge #1 with booking-service, REQ-PROP-03/04).

Requests are fired from many threads at once; each uses its own MySQL connection, so they genuinely race.
Skipped when MySQL is not reachable.

    .venv/bin/python -m pytest services/property-service/tests/test_availability_mysql.py -v
"""
from __future__ import annotations

import random
import time
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import jwt
import pymysql
import pytest
from app.config import PROPERTY_DB_NAME, Settings, load_settings
from app.main import create_property_app
from app.repository.base import RepositoryUnavailable
from app.repository.mysql import MySQLPropertyRepository
from fastapi.testclient import TestClient

SETTINGS = Settings(**{**load_settings().__dict__, "jwt_secret": "integration-secret-0123456789-abcdefgh"})
HOST = f"host-cal-{uuid.uuid4().hex[:6]}"
D = date.today() + timedelta(days=40)


def auth(sub, role):
    now = int(time.time())
    return {"Authorization": "Bearer " + jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600},
                                                    SETTINGS.jwt_secret, algorithm="HS256")}


HOST_T, SVC_T = auth(HOST, "host"), auth("booking-service", "service")


def day(n):
    return (D + timedelta(days=n)).isoformat()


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
    body = {"title": "Race house", "description": "d", "property_type": "HOUSE", "address_line": "1 Race St",
            "city": "San Jose", "state": "CA", "capacity": 4, "bedrooms": 2, "bathrooms": 1, "nightly_price": 150}
    r = client.post("/properties/create", json=body, headers=HOST_T)
    assert r.status_code == 201, r.text
    return r.json()["data"]["property_id"]


def avail(client, pid, headers=None, **body):
    return client.post("/properties/availability", json={"property_id": pid, **body}, headers=headers or {})


def race(fn, n):
    with ThreadPoolExecutor(max_workers=n) as pool:
        return list(pool.map(fn, range(n)))


def held(pid):
    return sql("SELECT night, availability_id FROM calendar_nights WHERE property_id = %s ORDER BY night", (pid,))


def events(pid):
    return sql("SELECT JSON_UNQUOTE(JSON_EXTRACT(envelope, '$.payload.action')) AS action FROM outbox_events"
               " WHERE topic = 'availability.updated' AND msg_key = %s ORDER BY id", (pid,))


def test_50_guests_reserve_the_same_nights_at_once_exactly_one_wins(client, pid):
    def attempt(i):
        return avail(client, pid, SVC_T, action="RESERVE", start_date=day(0), end_date=day(3),
                     reservation_id=f"res-{pid[-8:]}-{i}")

    responses = race(attempt, 50)
    codes = Counter(r.status_code for r in responses)
    assert codes == {200: 1, 409: 49}, codes
    assert {r.json()["error"]["code"] for r in responses if r.status_code == 409} == {"DATES_UNAVAILABLE"}
    winner = next(r.json()["data"] for r in responses if r.status_code == 200)
    nights = held(pid)
    assert [str(n["night"]) for n in nights] == [day(0), day(1), day(2)]
    assert {n["availability_id"] for n in nights} == {winner["availability_id"]}
    assert len(sql("SELECT 1 FROM availability_blocks WHERE property_id = %s AND status = 'ACTIVE'", (pid,))) == 1
    assert [e["action"] for e in events(pid)] == ["RESERVE"]  # losers wrote nothing


def test_40_random_overlapping_requests_never_hold_a_night_twice(client, pid):
    rnd = random.Random(7)
    ranges = [(s, s + rnd.randint(1, 4)) for s in (rnd.randint(0, 20) for _ in range(40))]

    def attempt(i):
        a, b = ranges[i]
        return avail(client, pid, SVC_T, action="RESERVE", start_date=day(a), end_date=day(b),
                     reservation_id=f"res-{pid[-8:]}-r{i}")

    responses = race(attempt, 40)
    won = [ranges[i] for i, r in enumerate(responses) if r.status_code == 200]
    assert all(r.status_code in (200, 409) for r in responses)
    claimed = [d for a, b in won for d in range(a, b)]
    assert len(claimed) == len(set(claimed))  # winners' nights never overlap
    assert len(held(pid)) == len(claimed)  # and the table holds exactly those nights
    assert len(events(pid)) == len(won)


def test_same_reservation_retried_concurrently_holds_once(client, pid):
    responses = race(lambda i: avail(client, pid, SVC_T, action="RESERVE", start_date=day(5), end_date=day(7),
                                     reservation_id=f"res-{pid[-8:]}-retry"), 10)
    assert [r.status_code for r in responses] == [200] * 10
    assert sorted(r.json()["data"]["already_reserved"] for r in responses) == [False] + [True] * 9
    assert len({r.json()["data"]["availability_id"] for r in responses}) == 1 and len(events(pid)) == 1


def test_two_hosts_tabs_block_overlapping_ranges_one_wins_disjoint_both_win(client, pid):
    overlap = race(lambda i: avail(client, pid, HOST_T, action="BLOCK", start_date=day(10 + i), end_date=day(13 + i)), 2)
    assert sorted(r.status_code for r in overlap) == [201, 409]
    disjoint = race(lambda i: avail(client, pid, HOST_T, action="BLOCK", start_date=day(20 + 3 * i),
                                    end_date=day(22 + 3 * i)), 2)
    assert [r.status_code for r in disjoint] == [201, 201]


def test_expected_version_race_first_commit_wins(client, pid):
    version = avail(client, pid, action="QUERY", start_date=day(0), end_date=day(1)).json()["data"]["availability_version"]
    responses = race(lambda i: avail(client, pid, HOST_T, action="BLOCK", start_date=day(2 * i), end_date=day(2 * i + 1),
                                     expected_version=version), 10)
    codes = Counter(r.status_code for r in responses)
    assert codes == {201: 1, 409: 9}, codes
    assert {r.json()["error"]["details"]["current_version"] for r in responses if r.status_code == 409} == {version + 1}


def test_release_frees_nights_for_the_next_guest_and_search_agrees(client, pid):
    rid = f"res-{pid[-8:]}-rel"
    r = avail(client, pid, SVC_T, action="RESERVE", start_date=day(0), end_date=day(2), reservation_id=rid)
    assert r.status_code == 200

    def found(check_in, check_out):  # this test's own host only, so the answer is never on a later page
        body = {"host_id": HOST, "check_in": check_in, "check_out": check_out}
        return pid in [p["property_id"] for p in client.post("/properties/search", json=body, headers=HOST_T).json()["data"]]

    assert not found(day(0), day(2)) and found(day(2), day(4))
    assert avail(client, pid, SVC_T, action="RELEASE", reservation_id=rid).json()["data"]["released"] is True
    assert not held(pid)
    r = avail(client, pid, SVC_T, action="RESERVE", start_date=day(0), end_date=day(2), reservation_id=rid + "-2")
    assert r.status_code == 200
    assert [e["action"] for e in events(pid)] == ["RESERVE", "RELEASE", "RESERVE"]


def test_version_equals_number_of_events(client, pid):
    """Every committed calendar change bumped availability_version once and wrote exactly one outbox row."""
    for i in range(3):
        avail(client, pid, HOST_T, action="BLOCK", start_date=day(i * 2), end_date=day(i * 2 + 1))
    version = sql("SELECT availability_version FROM properties WHERE property_id = %s", (pid,))[0]["availability_version"]
    assert version == len(events(pid)) == 3
