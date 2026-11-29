"""US-16 no-index control (R-9.5) against REAL MySQL: SEARCH_IGNORE_INDEXES=1 changes the plan, never the answer.

    make up && .venv/bin/python -m pytest tests/integration/test_search_noindex.py -v
"""
from __future__ import annotations

import sys
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

pytest.importorskip("pymysql")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "services" / "property-service"))

from app.config import load_settings  # noqa: E402
from app.main import create_property_app  # noqa: E402
from app.models.search import SearchRequest  # noqa: E402
from app.repository.base import RepositoryUnavailable  # noqa: E402
from app.repository.mysql import MySQLPropertyRepository  # noqa: E402

LISTING_INDEXES = {"idx_prop_search", "idx_prop_rating", "idx_prop_host"}
CHECK_IN = date.today() + timedelta(days=30)
WORKLOADS = [  # the five patterns of tests/performance/cache_compare.py
    {"city": "San Jose"},
    {"city": "San Francisco", "min_price": 80, "max_price": 250, "property_type": "APARTMENT"},
    {"city": "San Jose", "check_in": CHECK_IN, "check_out": CHECK_IN + timedelta(days=3), "guests": 2},
    {"amenities": ["wifi", "kitchen"], "min_rating": 4, "sort": "price_asc"},
    {"page": 3, "page_size": 20},
]


@pytest.fixture(scope="module")
def services():
    indexed = load_settings()
    try:
        MySQLPropertyRepository(indexed).ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable: {exc}")
    plain = create_property_app(MySQLPropertyRepository(indexed), indexed).state.service
    no_index = replace(indexed, search_ignore_indexes=True)
    return plain, create_property_app(MySQLPropertyRepository(no_index), no_index).state.service


@pytest.mark.parametrize("body", WORKLOADS, ids=["city", "city+price+type", "city+dates+guests", "amenities+rating", "page3"])
def test_same_rows_same_order_same_total_and_an_honest_strategy_label(services, body):
    plain, no_index = services
    rows_a, total_a, meta_a = plain.search(None, SearchRequest(**body))
    rows_b, total_b, meta_b = no_index.search(None, SearchRequest(**body))
    assert (rows_b, total_b) == (rows_a, total_a)
    assert (meta_a["cache"], meta_a["strategy"]) == ("BYPASS", "mysql_indexed")
    assert (meta_b["cache"], meta_b["strategy"]) == ("BYPASS", "mysql_no_index")


def test_mysql_plan_never_uses_a_listing_index_in_no_index_mode():
    settings = replace(load_settings(), search_ignore_indexes=True)
    repo = MySQLPropertyRepository(settings)
    try:
        repo.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable: {exc}")
    with repo._transaction() as cur:
        for where in ("p.status = 'ACTIVE' AND p.city = 'San Jose'",
                      "p.status = 'ACTIVE' AND p.city = 'San Jose' AND p.property_type = 'APARTMENT'",
                      "p.host_id = 'host-x' AND p.status = 'ACTIVE'"):
            cur.execute(f"EXPLAIN SELECT p.property_id FROM {repo.search_from()} WHERE {where}"
                        " ORDER BY p.rating DESC LIMIT 20")
            plan = cur.fetchall()
            used = {row["key"] for row in plan if row["table"] == "p"}
            assert not used & LISTING_INDEXES, plan


def test_the_switch_is_off_unless_explicitly_set(monkeypatch):
    monkeypatch.delenv("SEARCH_IGNORE_INDEXES", raising=False)
    assert load_settings().search_ignore_indexes is False
    assert MySQLPropertyRepository(load_settings()).search_from() == "properties p"
    monkeypatch.setenv("SEARCH_IGNORE_INDEXES", "1")
    assert load_settings().search_ignore_indexes is True
