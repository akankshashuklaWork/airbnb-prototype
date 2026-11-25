"""Loads a repeatable synthetic dataset into property_db for the performance tests (REQ-PERF-01, REQ-PERF-05).

    .venv/bin/python tests/performance/seed_properties.py --count 2000      # add (or top up to) 2000 listings
    .venv/bin/python tests/performance/seed_properties.py --clean           # remove them again

Listings are ACTIVE, belong to host `host-perf` and have ids `property-perf-NNNNN`. The generator is seeded, so the same
count always gives the same data. About a third of the listings get one or two host blocks in the next 60 days (rows in
availability_blocks and calendar_nights), so date searches have something to exclude. Env: MYSQL_HOST, MYSQL_PORT (3307),
PROPERTY_DB_PASSWORD. This is not the evaluation data set of US-37.
"""
from __future__ import annotations

import argparse
import os
import random
from datetime import date, timedelta

import pymysql

HOST = "host-perf"
CITIES = [("San Jose", "CA", 30), ("San Francisco", "CA", 20), ("Austin", "TX", 15), ("Seattle", "WA", 12),
          ("Denver", "CO", 8), ("Portland", "OR", 7), ("Miami", "FL", 5), ("Boston", "MA", 3)]
TYPES = ["APARTMENT", "HOUSE", "CONDO", "ROOM", "CABIN", "LOFT", "VILLA"]
AMENITIES = ["wifi", "kitchen", "parking", "pool", "air_conditioning", "heating", "washer", "dryer", "workspace", "gym",
             "ev_charger", "tv", "hot_tub", "bbq", "balcony", "fireplace"]


def connect() -> pymysql.connections.Connection:
    env = os.environ
    return pymysql.connect(host=env.get("MYSQL_HOST", "127.0.0.1"), port=int(env.get("MYSQL_PORT", "3307")), user="property_svc",
                           password=env.get("PROPERTY_DB_PASSWORD", "dev_property_pw"), database="property_db", autocommit=False)


def seed(count: int) -> int:
    rnd = random.Random(42)
    today = date.today()
    conn = connect()
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM properties WHERE host_id = %s", (HOST,))
        have = cur.fetchone()[0]
        props, amen, blocks, nights = [], [], [], []
        for i in range(count):
            pid = f"property-perf-{i:05d}"
            city, state, _ = rnd.choices(CITIES, [c[2] for c in CITIES])[0]
            price = round(min(900, max(35, rnd.lognormvariate(4.9, 0.5))), 2)
            cap = rnd.choice([1, 2, 2, 3, 4, 4, 5, 6, 8, 10])
            props.append((pid, HOST, f"Perf stay {i}", "synthetic listing for load tests", rnd.choice(TYPES), f"{i} Perf Way", city,
                          state, cap, max(0, cap // 2), 1.0, price, round(rnd.uniform(3.0, 5.0), 2)))
            amen += [(pid, a) for a in rnd.sample(AMENITIES, rnd.randint(0, 6))]
            taken: set[date] = set()  # a night can be held only once (the primary key of calendar_nights)
            if rnd.random() < 0.33:
                for b in range(rnd.randint(1, 2)):
                    start = today + timedelta(days=rnd.randint(1, 55))
                    length = rnd.randint(2, 6)
                    days = {start + timedelta(days=d) for d in range(length)}
                    if days & taken:
                        continue
                    taken |= days
                    aid = f"avail-perf-{i:05d}-{b}"
                    blocks.append((aid, pid, start, start + timedelta(days=length)))
                    nights += [(pid, d, aid) for d in sorted(days)]
        if have >= count:
            conn.close()
            return have
        cur.execute("DELETE FROM properties WHERE host_id = %s", (HOST,))  # the generator is deterministic: start clean
        cur.executemany("INSERT INTO properties (property_id, host_id, title, description, property_type, address_line, city,"
                        " state, capacity, bedrooms, bathrooms, nightly_price, rating) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", props)
        cur.executemany("INSERT INTO property_amenities (property_id, amenity) VALUES (%s,%s)", amen)
        cur.executemany("INSERT INTO availability_blocks (availability_id, property_id, start_date, end_date, status, source)"
                        " VALUES (%s,%s,%s,%s,'ACTIVE','HOST')", blocks)
        cur.executemany("INSERT INTO calendar_nights (property_id, night, availability_id) VALUES (%s,%s,%s)", nights)
    conn.commit()
    conn.close()
    return count


def clean() -> int:
    conn = connect()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM properties WHERE host_id = %s", (HOST,))  # amenities, images, blocks and nights cascade
        n = cur.rowcount
    conn.commit()
    conn.close()
    return n


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--count", type=int, default=2000)
    parser.add_argument("--clean", action="store_true")
    args = parser.parse_args()
    print(f"removed {clean()} listings" if args.clean else f"{seed(args.count)} synthetic listings are in property_db")
