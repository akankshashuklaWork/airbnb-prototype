"""US-12 oracle test against a REAL MySQL (REQ-GW-02, REQ-PROP-02).

Builds 80 listings in a city unique to this run (fixed random seed), books some nights, then for every filter and
10 combined cases compares the API's results (all pages, in order) with an ORACLE: a deliberately simple Python
filter over the raw table rows. Any mismatch fails. Skipped when MySQL is not reachable.

    .venv/bin/python -m pytest services/property-service/tests/test_search_mysql.py -v
"""
from __future__ import annotations

import random
import time
import uuid
from datetime import date, timedelta
from decimal import Decimal

import jwt
import pymysql
import pytest
from app.config import PROPERTY_DB_NAME, Settings, load_settings
from app.main import create_property_app
from app.repository.base import RepositoryUnavailable
from app.repository.mysql import MySQLPropertyRepository
from fastapi.testclient import TestClient

SETTINGS = Settings(**{**load_settings().__dict__, "jwt_secret": "integration-secret-0123456789-abcdefgh"})
CITY = f"Oracle City {uuid.uuid4().hex[:8]}"
HOSTS = ["host-oracle-a", "host-oracle-b"]
D0 = date.today() + timedelta(days=20)
TYPES = ["APARTMENT", "HOUSE", "CONDO", "LOFT"]
AMENITIES = ["wifi", "kitchen", "parking", "pool", "workspace"]


def auth(sub, role="host"):
    now = int(time.time())
    return {"Authorization": "Bearer " + jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600},
                                                    SETTINGS.jwt_secret, algorithm="HS256")}


def sql(query, params=(), many=None):
    s = SETTINGS
    conn = pymysql.connect(host=s.mysql_host, port=s.mysql_port, user=s.mysql_user, password=s.mysql_password,
                           database=PROPERTY_DB_NAME, cursorclass=pymysql.cursors.DictCursor, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.executemany(query, many) if many is not None else cur.execute(query, params)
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
    c = TestClient(create_property_app(repo, SETTINGS), raise_server_exceptions=False)
    rnd = random.Random(12)  # fixed seed: the same dataset every run
    for i in range(80):
        body = {"title": f"Oracle {i}", "description": "seeded", "property_type": rnd.choice(TYPES),
                "address_line": f"{i} Oracle Way", "city": CITY, "state": "CA", "capacity": rnd.randint(1, 8),
                "bedrooms": rnd.randint(0, 4), "bathrooms": 1, "nightly_price": rnd.randrange(50, 400, 5),
                "amenities": rnd.sample(AMENITIES, rnd.randint(0, 4)),
                "status": rnd.choices(["ACTIVE", "INACTIVE", "DRAFT"], [8, 1, 1])[0]}
        r = c.post("/properties/create", json=body, headers=auth(HOSTS[i % 2]))
        assert r.status_code == 201, r.text
        pid = r.json()["data"]["property_id"]
        # rating is system-maintained (reviews, REQ-PROP-06), so the test sets it directly
        sql("UPDATE properties SET rating = %s WHERE property_id = %s", (Decimal(rnd.randint(30, 50)) / 10, pid))
        if i % 9 == 0:
            sql("UPDATE properties SET status = 'DELETED' WHERE property_id = %s", (pid,))
        if rnd.random() < 0.4:  # book 1-4 nights somewhere in the 2-week window
            start = D0 + timedelta(days=rnd.randint(0, 12))
            nights = [start + timedelta(days=k) for k in range(rnd.randint(1, 4))]
            block = f"avail-{uuid.uuid4()}"
            sql("INSERT INTO availability_blocks (availability_id, property_id, start_date, end_date, source)"
                " VALUES (%s, %s, %s, %s, 'HOST')", (block, pid, nights[0], nights[-1] + timedelta(days=1)))
            sql("INSERT INTO calendar_nights (property_id, night, availability_id) VALUES (%s, %s, %s)",
                many=[(pid, n, block) for n in nights])
    return c


def oracle(f, statuses=("ACTIVE",)):
    """Independent answer: load raw rows, filter with plain Python, sort the documented way."""
    rows = sql("SELECT * FROM properties WHERE city = %s", (CITY,))
    amen = {}
    for r in sql("SELECT a.property_id, a.amenity FROM property_amenities a JOIN properties p USING (property_id)"
                 " WHERE p.city = %s", (CITY,)):
        amen.setdefault(r["property_id"], set()).add(r["amenity"])
    booked = {}
    for r in sql("SELECT n.property_id, n.night FROM calendar_nights n JOIN properties p USING (property_id)"
                 " WHERE p.city = %s", (CITY,)):
        booked.setdefault(r["property_id"], set()).add(r["night"])
    out = []
    for p in rows:
        pid = p["property_id"]
        if p["status"] not in statuses:
            continue
        if "min_price" in f and p["nightly_price"] < f["min_price"]:
            continue
        if "max_price" in f and p["nightly_price"] > f["max_price"]:
            continue
        if "property_type" in f and p["property_type"] != f["property_type"]:
            continue
        if "guests" in f and p["capacity"] < f["guests"]:
            continue
        if "min_rating" in f and p["rating"] < Decimal(str(f["min_rating"])):
            continue
        if "host_id" in f and p["host_id"] != f["host_id"]:
            continue
        if not set(f.get("amenities", [])) <= amen.get(pid, set()):
            continue
        if "check_in" in f:
            ci, co = date.fromisoformat(f["check_in"]), date.fromisoformat(f["check_out"])
            if any(ci <= n < co for n in booked.get(pid, set())):
                continue
        out.append(p)
    sort = f.get("sort", "rating_desc")
    key = {"rating_desc": lambda p: (-p["rating"], p["nightly_price"], pid_of(p)),
           "price_asc": lambda p: (p["nightly_price"], -p["rating"], pid_of(p)),
           "price_desc": lambda p: (-p["nightly_price"], -p["rating"], pid_of(p))}[sort]
    return [p["property_id"] for p in sorted(out, key=key)]


def pid_of(p):
    return p["property_id"]


def api_all_pages(client, f, page_size=7, headers=None):
    got, page, total = [], 1, None
    while True:
        r = client.post("/properties/search", json={"city": CITY, **f, "page": page, "page_size": page_size},
                        headers=headers or {})
        assert r.status_code == 200, r.text
        body = r.json()
        total = body["page"]["total"]
        got += [row["property_id"] for row in body["data"]]
        if not body["data"]:
            return got, total
        page += 1


def d(n):
    return (D0 + timedelta(days=n)).isoformat()


SINGLE = [
    {}, {"min_price": 150}, {"max_price": 120}, {"property_type": "HOUSE"}, {"guests": 5},
    {"amenities": ["kitchen"]}, {"amenities": ["wifi", "parking"]}, {"min_rating": 4.5},
    {"check_in": d(3), "check_out": d(6)}, {"sort": "price_asc"}, {"sort": "price_desc"},
]
COMBINED = [  # REQ-GW-02 asks for 10 combined-filter cases
    {"min_price": 100, "max_price": 250, "guests": 2},
    {"property_type": "APARTMENT", "amenities": ["wifi"], "sort": "price_asc"},
    {"check_in": d(0), "check_out": d(14), "guests": 3},
    {"check_in": d(5), "check_out": d(7), "min_rating": 4.0, "amenities": ["kitchen", "workspace"]},
    {"max_price": 200, "min_rating": 3.5, "sort": "price_desc"},
    {"property_type": "LOFT", "guests": 2, "check_in": d(1), "check_out": d(3)},
    {"amenities": ["pool", "parking"], "min_price": 80},
    {"min_price": 300, "max_price": 395, "property_type": "CONDO"},
    {"guests": 6, "amenities": ["wifi"], "check_in": d(10), "check_out": d(12), "sort": "price_asc"},
    {"min_price": 50, "max_price": 395, "min_rating": 3.0, "guests": 1, "amenities": ["kitchen"],
     "property_type": "HOUSE", "check_in": d(2), "check_out": d(9), "sort": "price_desc"},
]


@pytest.mark.parametrize("f", SINGLE + COMBINED, ids=lambda f: ",".join(f) or "no-filter")
def test_api_matches_oracle(client, f):
    got, total = api_all_pages(client, f)
    expected = oracle(f)
    assert got == expected  # same listings, same order, across every page
    assert total == len(expected)


def test_host_search_includes_own_drafts_and_inactive(client):
    f = {"host_id": HOSTS[0]}
    got, _ = api_all_pages(client, f, headers=auth(HOSTS[0]))
    assert got == oracle(f, statuses=("DRAFT", "ACTIVE", "INACTIVE"))
    assert set(got) > set(oracle(f))  # strictly more than a guest would see (this seed has drafts)


def test_dataset_is_not_trivial(client):
    """Guards the oracle test itself: every case must not just compare two empty lists."""
    nonempty = sum(1 for f in SINGLE + COMBINED if oracle(f))
    assert nonempty >= 15, nonempty
