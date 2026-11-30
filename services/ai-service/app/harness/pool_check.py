"""Live check: the AI parser's property search against a real property-service and real MySQL.

Seeds five listings in a throwaway city, asks for them the way a guest would, compares the pool the parser builds
with the hard limits against the pool the old search (city, dates, guests only) would have built, then deletes
everything it created (only rows of host-livecheck).

Needs MySQL (make up) and a property-service. Run from services/ai-service:

    PROPERTY_SERVICE_URL=http://127.0.0.1:8002 python -m app.harness.pool_check
"""
from __future__ import annotations

import os
import sys

import pymysql

from ..agents.parser import HttpPropertySearch, ParserAgent
from ..agents.requirements import Requirements, parse_request
from .guard import ActionGuard
from .runner import Context

BASE = os.environ.get("PROPERTY_SERVICE_URL", "http://127.0.0.1:8002")
HOST, CITY = "host-livecheck", "Livecheckville"

# id suffix, nightly price, amenities, rating
LISTINGS = [
    ("A", 80, ["wifi", "kitchen"], 4.0),
    ("B", 95, ["wifi"], 4.2),                      # in budget, missing kitchen
    ("C", 120, ["wifi", "kitchen"], 4.9),          # has everything, over budget
    ("D", 60, [], 3.5),                            # cheap, no amenities
    ("E", 90, ["wifi", "kitchen", "parking"], 4.8),
]


def connect():
    env = os.environ
    return pymysql.connect(
        host=env.get("MYSQL_HOST", "127.0.0.1"), port=int(env.get("MYSQL_PORT", "3307")), user="property_svc",
        password=env.get("PROPERTY_DB_PASSWORD", "dev_property_pw"), database="property_db", autocommit=True,
    )


def seed():
    conn = connect()
    with conn.cursor() as cur:
        for key, price, amenities, rating in LISTINGS:
            pid = f"property-livecheck-{key}"
            cur.execute(
                "INSERT INTO properties (property_id, host_id, title, description, property_type, address_line, city,"
                " state, capacity, bedrooms, bathrooms, nightly_price, rating)"
                " VALUES (%s,%s,%s,%s,'APARTMENT',%s,%s,'CA',4,2,1.0,%s,%s)",
                (pid, HOST, f"Livecheck {key}", "temporary live-check listing", f"{key} Test Way", CITY, price, rating),
            )
            for a in amenities:
                cur.execute("INSERT INTO property_amenities (property_id, amenity) VALUES (%s,%s)", (pid, a))
    conn.close()


def clean():
    conn = connect()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM properties WHERE host_id = %s", (HOST,))
        n = cur.rowcount
    conn.close()
    return n


def keys(properties):
    return sorted(p["property_id"].rsplit("-", 1)[1] for p in properties)


class Store:
    def __init__(self):
        self.pools = []

    def save(self, pool):
        self.pools.append(pool)
        return pool


def main() -> int:
    ok = True
    search = HttpPropertySearch(BASE)
    try:
        clean()
        seed()
        described = ", ".join(f"{k}=${p} {a or 'no amenities'}" for k, p, a, _ in LISTINGS)
        print(f"seeded {len(LISTINGS)} listings in {CITY}: {described}")

        text = f"We are 2 guests visiting {CITY}, under $100 per night with wifi and kitchen"
        reqs = parse_request(text).requirements
        print(f"\nrequest: {text!r}")
        print(f"parsed: city={reqs.city} guests={reqs.guests} max_price={reqs.max_price_per_night} "
              f"amenities={reqs.required_amenities}")
        old = keys(search.search(Requirements(city=reqs.city, guests=reqs.guests)))
        new = keys(search.search(reqs))
        print(f"pool before the change (city + guests only): {old}")
        print(f"pool after the change (budget + amenities):  {new}")
        expect = ["A", "E"]
        print(f"expected {expect}: {'PASS' if new == expect else 'FAIL'}")
        ok &= new == expect and old == sorted(k for k, *_ in LISTINGS)

        text2 = f"2 guests in {CITY} with wifi, a kitchen and parking, rating at least 4.5"
        reqs2 = parse_request(text2).requirements
        new2 = keys(search.search(reqs2))
        print(f"\nrequest: {text2!r}")
        print(f"parsed: min_rating={reqs2.min_rating} amenities={reqs2.required_amenities}")
        print(f"pool: {new2}; expected ['E']: {'PASS' if new2 == ['E'] else 'FAIL'}")
        ok &= new2 == ["E"]

        text3 = f"2 guests in {CITY} under $20 per night with wifi"
        store = Store()
        agent = ParserAgent(search, store)
        envelope = {"trace_id": "trace-livecheck", "payload": {"task_id": "task-livecheck", "request_text": text3}}
        out = agent.handle(envelope, Context({}, set(), ActionGuard("parser")))
        print(f"\nno-match request: {text3!r}")
        print(f"pool_size={out[0].payload['pool_size']} warnings={out[0].payload['warnings']}")
        ok &= out[0].payload["pool_size"] == 0 and bool(out[0].payload["warnings"])
    finally:
        print(f"\ncleanup: deleted {clean()} listings")
    print("\nRESULT:", "all checks passed" if ok else "A CHECK FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
