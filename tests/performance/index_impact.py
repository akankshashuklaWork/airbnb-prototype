"""What the search indexes are worth (REQ-PERF-05): the same five search queries with and without `idx_prop_search`,
`idx_prop_rating` and `idx_prop_host`, straight against MySQL (no service in between).

    .venv/bin/python tests/performance/index_impact.py --out docs/evidence/perf/index

"Without" means `IGNORE INDEX (...)` on the query: the table is not changed. For each query and each case it times
`--repeats` runs (p50, p95) and saves MySQL's own `EXPLAIN ANALYZE` plan to index_explain.txt. The SQL is the shape the
service builds (services/property-service/app/repository/mysql.py, `search`): status filter, the filters of the request,
the sort, LIMIT 20. Env: MYSQL_HOST, MYSQL_PORT (3307), PROPERTY_DB_PASSWORD.
"""
from __future__ import annotations

import argparse
import csv
import os
import statistics
import time
from datetime import date, timedelta

import pymysql

IGNORE = "IGNORE INDEX (idx_prop_search, idx_prop_rating, idx_prop_host)"
NIGHT0 = date.today() + timedelta(days=14)
QUERIES = {
    "1 city": ("p.status = 'ACTIVE' AND p.city = 'San Jose'", "p.rating DESC, p.nightly_price ASC", ()),
    "2 city+price+type": ("p.status = 'ACTIVE' AND p.city = 'San Francisco' AND p.nightly_price BETWEEN 80 AND 250"
                          " AND p.property_type = 'APARTMENT'", "p.rating DESC, p.nightly_price ASC", ()),
    "3 city+dates+guests": ("p.status = 'ACTIVE' AND p.city = 'San Jose' AND p.capacity >= 2 AND NOT EXISTS (SELECT 1 FROM"
                            " calendar_nights n WHERE n.property_id = p.property_id AND n.night >= %s AND n.night < %s)",
                            "p.rating DESC, p.nightly_price ASC", (NIGHT0, NIGHT0 + timedelta(days=3))),
    "4 amenities+rating": ("p.status = 'ACTIVE' AND p.rating >= 4 AND (SELECT COUNT(*) FROM property_amenities a WHERE"
                           " a.property_id = p.property_id AND a.amenity IN ('wifi','kitchen')) = 2", "p.nightly_price ASC", ()),
    "5 no filter": ("p.status = 'ACTIVE'", "p.rating DESC, p.nightly_price ASC", ()),
}


def connect() -> pymysql.connections.Connection:
    env = os.environ
    return pymysql.connect(host=env.get("MYSQL_HOST", "127.0.0.1"), port=int(env.get("MYSQL_PORT", "3307")), user="property_svc",
                           password=env.get("PROPERTY_DB_PASSWORD", "dev_property_pw"), database="property_db", autocommit=True)


def sql_for(where: str, order: str, hint: str) -> str:
    return f"SELECT p.property_id FROM properties p {hint} WHERE {where} ORDER BY {order} LIMIT 20"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repeats", type=int, default=100)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    rows, plans = [], []
    with connect().cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM properties")
        total = cur.fetchone()[0]
        for name, (where, order, params) in QUERIES.items():
            for case, hint in (("with indexes", ""), ("without indexes", IGNORE)):
                query = sql_for(where, order, hint)
                times = []
                for _ in range(args.repeats):
                    t0 = time.perf_counter()
                    cur.execute(query, params)
                    cur.fetchall()
                    times.append((time.perf_counter() - t0) * 1000)
                times.sort()
                rows.append({"query": name, "case": case, "rows_in_table": total, "p50_ms": round(statistics.median(times), 2),
                             "p95_ms": round(times[int(0.95 * len(times)) - 1], 2)})
                cur.execute("EXPLAIN ANALYZE " + query, params)
                plans.append(f"=== {name} / {case}\n{cur.fetchone()[0]}\n")
                print(rows[-1], flush=True)
    with open(f"{args.out}/index_impact.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(f"{args.out}/index_explain.txt", "w") as f:
        f.write("\n".join(plans))
