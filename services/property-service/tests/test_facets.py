"""POST /properties/facets (docs/api-specification.md 3): suggestions and bounds for the search bar and filters.

The contract is checked on the in-memory repository, then the same questions are put to a REAL MySQL and compared with
plain SQL written independently of the repository code (skipped when MySQL is not reachable).
"""
import uuid
from decimal import Decimal

import pymysql
import pytest
from app.config import PROPERTY_DB_NAME, Settings, load_settings
from app.main import create_property_app
from app.repository.base import RepositoryUnavailable
from app.repository.memory import InMemoryPropertyRepository
from fastapi.testclient import TestClient
from test_search import SETTINGS, prop, token

VOCABULARY = 16


@pytest.fixture
def repo():
    r = InMemoryPropertyRepository()
    rows = [
        prop("p1", city="San Jose", state="CA", nightly_price=Decimal("90"), capacity=2),
        prop("p2", city="San Jose", state="CA", nightly_price=Decimal("250"), capacity=6, property_type="HOUSE"),
        prop("p3", city="San Francisco", state="CA", nightly_price=Decimal("150"), capacity=4),
        prop("p4", city="Santa Cruz", state="CA", nightly_price=Decimal("120"), capacity=3, property_type="CABIN"),
        prop("p5", city="Austin", state="TX", nightly_price=Decimal("60"), capacity=10),
        prop("p6", city="San Jose", state="CA", nightly_price=Decimal("5"), capacity=16, status="INACTIVE"),
        prop("p7", city="San Diego", state="CA", status="DELETED"),
        prop("p8", city="San Mateo", state="CA", status="DRAFT"),
    ]
    for p in rows:
        r.properties[p.property_id] = p
    return r


@pytest.fixture
def client(repo):
    return TestClient(create_property_app(repo=repo, settings=SETTINGS), raise_server_exceptions=False)


def facets(client, body=None):
    r = client.post("/properties/facets", json=body or {})
    assert r.status_code == 200, r.text
    return r.json()["data"]


def test_it_is_public_and_counts_only_active_listings_most_first(client):
    d = facets(client)
    assert d["cities"] == [
        {"city": "San Jose", "state": "CA", "count": 2}, {"city": "Austin", "state": "TX", "count": 1},
        {"city": "San Francisco", "state": "CA", "count": 1}, {"city": "Santa Cruz", "state": "CA", "count": 1},
    ]
    assert d["property_types"] == [{"type": "APARTMENT", "count": 3}, {"type": "CABIN", "count": 1},
                                   {"type": "HOUSE", "count": 1}]
    assert d["price"] == {"min": 60.0, "max": 250.0}
    assert d["capacity"] == {"max": 10}  # the INACTIVE listing (5 dollars, 16 guests) does not count


def test_the_typed_text_narrows_everything_ignoring_case(client):
    d = facets(client, {"city": "san j"})
    assert d["cities"] == [{"city": "San Jose", "state": "CA", "count": 2}]
    assert d["property_types"] == [{"type": "APARTMENT", "count": 1}, {"type": "HOUSE", "count": 1}]
    assert d["price"] == {"min": 90.0, "max": 250.0} and d["capacity"] == {"max": 6}
    assert [c["city"] for c in facets(client, {"city": "SAN"})["cities"]] == ["San Jose", "San Francisco", "Santa Cruz"]


def test_text_in_the_middle_of_a_name_is_not_a_match_and_nothing_found_gives_empty_lists_and_nulls(client):
    d = facets(client, {"city": "Jose"})
    assert d["cities"] == [] and d["property_types"] == [] and d["price"] is None and d["capacity"] == {"max": None}
    assert len(d["amenities"]) == VOCABULARY and "wifi" in d["amenities"]  # the vocabulary does not depend on the text


def test_it_never_returns_more_than_twenty_cities(repo, client):
    for i in range(30):
        repo.properties[f"c{i}"] = prop(f"c{i}", city=f"Town {i:02d}", state="CA")
    assert len(facets(client)["cities"]) == 20


@pytest.mark.parametrize("body", [{"city": ""}, {"city": "x" * 81}, {"city": 5}, {"unknown": 1}])
def test_bad_requests_are_422(client, body):
    assert client.post("/properties/facets", json=body).status_code == 422


def test_a_token_is_not_needed_but_a_valid_one_changes_nothing(client):
    a = client.post("/properties/facets", json={}, headers=token("guest-1", "guest")).json()["data"]
    assert a == facets(client)


# ------------------------------------------------------------------ real MySQL
@pytest.fixture(scope="module")
def mysql():
    from app.repository.mysql import MySQLPropertyRepository

    settings = Settings(**{**load_settings().__dict__, "jwt_secret": SETTINGS.jwt_secret})
    repo = MySQLPropertyRepository(settings)
    try:
        repo.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable: {exc}")
    return TestClient(create_property_app(repo, settings), raise_server_exceptions=False), settings


def sql(settings, query, params=()):
    conn = pymysql.connect(host=settings.mysql_host, port=settings.mysql_port, user=settings.mysql_user,
                           password=settings.mysql_password, database=PROPERTY_DB_NAME,
                           cursorclass=pymysql.cursors.DictCursor, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()
    finally:
        conn.close()


def test_real_mysql_answers_like_plain_sql_and_a_wildcard_is_just_text(mysql):
    client, settings = mysql
    tag = uuid.uuid4().hex[:6]
    made = []
    seeds = [(f"Zq{tag} Bay", 80, 2, "LOFT", "ACTIVE"), (f"Zq{tag} Bay", 300, 9, "VILLA", "ACTIVE"),
             (f"Zq{tag} Hill", 120, 4, "LOFT", "ACTIVE"), (f"Zq{tag} Hill", 10, 16, "LOFT", "INACTIVE")]
    for city, price, cap, typ, status in seeds:
        body = {"title": "t", "description": "d", "property_type": typ, "address_line": "1 St", "city": city,
                "state": "CA", "capacity": cap, "bedrooms": 1, "bathrooms": 1, "nightly_price": price, "status": status}
        r = client.post("/properties/create", json=body, headers=token("host-facets", "host"))
        assert r.status_code == 201, r.text
        made.append(r.json()["data"]["property_id"])
    try:
        d = client.post("/properties/facets", json={"city": f"zq{tag}"}).json()["data"]
        cities = sql(settings, "SELECT city, state, COUNT(*) n FROM properties WHERE status='ACTIVE' AND city LIKE %s"
                               " GROUP BY city, state ORDER BY n DESC, city", (f"Zq{tag}%",))
        assert d["cities"] == [{"city": r["city"], "state": r["state"], "count": r["n"]} for r in cities]
        agg = sql(settings, "SELECT MIN(nightly_price) lo, MAX(nightly_price) hi, MAX(capacity) cap FROM properties"
                            " WHERE status='ACTIVE' AND city LIKE %s", (f"Zq{tag}%",))[0]
        assert d["price"] == {"min": float(agg["lo"]), "max": float(agg["hi"])} and d["capacity"] == {"max": agg["cap"]}
        assert d["price"] == {"min": 80.0, "max": 300.0} and d["capacity"] == {"max": 9}  # the INACTIVE listing is left out
        assert {t["type"]: t["count"] for t in d["property_types"]} == {"LOFT": 2, "VILLA": 1}
        for wildcard in ("%", "_", "Zq%", "Zq_"):  # typed text, never a pattern
            assert client.post("/properties/facets", json={"city": wildcard}).json()["data"]["cities"] == [], wildcard
    finally:
        for pid in made:
            sql(settings, "DELETE FROM property_amenities WHERE property_id=%s", (pid,))
            sql(settings, "DELETE FROM property_images WHERE property_id=%s", (pid,))
            sql(settings, "DELETE FROM properties WHERE property_id=%s", (pid,))
