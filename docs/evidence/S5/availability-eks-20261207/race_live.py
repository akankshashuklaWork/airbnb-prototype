"""R-13.3 on the deployed services: concurrent availability updates to one property over HTTP, through property-service.

Runs in a pod next to the services (Kubernetes namespace airbnb-bench). Creates a host and a listing through the real APIs,
then fires concurrent updates at POST /properties/availability and reads the ledger back from MySQL.
  1. 50 RESERVEs of the same nights (as booking-service would): exactly one 200, 49 409 DATES_UNAVAILABLE.
  2. Two host BLOCKs of overlapping ranges at the same moment, both with the same expected_version: one wins.
  3. The same reservation_id sent 10 times at once: held once (idempotent).
Prints one JSON report. Exit 1 when an expectation fails.
"""
import json
import os
import secrets
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import httpx
import jwt
import pymysql

USER, PROP = "http://user-service:8001", "http://property-service:8002"
SECRET = os.environ["JWT_SECRET"]
run = str(int(time.time()))
start = date.today() + timedelta(days=200)
day = lambda n: (start + timedelta(days=n)).isoformat()  # noqa: E731


def token(sub, role):
    now = int(time.time())
    return {"Authorization": "Bearer " + jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 900}, SECRET, "HS256")}


def race(fn, n):
    with ThreadPoolExecutor(max_workers=n) as pool:
        return list(pool.map(fn, range(n)))


def sql(query, params=()):
    conn = pymysql.connect(host=os.environ["MYSQL_HOST"], port=int(os.environ.get("MYSQL_PORT", "3306")), user="property_svc",
                           password=os.environ["PROPERTY_DB_PASSWORD"], database="property_db",
                           cursorclass=pymysql.cursors.DictCursor, autocommit=True)
    try:
        with conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()
    finally:
        conn.close()


report, ok = {"run": run, "started_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, True
with httpx.Client(timeout=30) as c:
    pw = "Race-" + secrets.token_hex(8)
    email = f"race.{run}@example.test"
    assert c.post(f"{USER}/hosts/create", json={"name": f"Race Host {run}", "email": email, "password": pw}).status_code == 201
    login = c.post(f"{USER}/auth/login", json={"email": email, "password": pw, "role": "host"}).json()["data"]
    host = {"Authorization": "Bearer " + login["token"]}
    created = c.post(f"{PROP}/properties/create", headers=host, json={
        "title": f"Race house {run}", "description": "Listing for the R-13.3 race check.", "property_type": "HOUSE",
        "address_line": "1 Race St", "city": f"Raceville {run[-5:]}", "state": "CA", "capacity": 4, "bedrooms": 2,
        "bathrooms": 1, "nightly_price": 150, "amenities": ["wifi"], "status": "ACTIVE"})
    assert created.status_code == 201, created.text
    pid = created.json()["data"]["property_id"]
    report["property_id"] = pid
    svc = token("booking-service", "service")
    post = lambda body, h: httpx.post(f"{PROP}/properties/availability", json={"property_id": pid, **body}, headers=h, timeout=30)  # noqa: E731

    # 1. 50 guests' reservations for the same three nights
    t0 = time.perf_counter()
    rs = race(lambda i: post({"action": "RESERVE", "start_date": day(0), "end_date": day(3),
                              "reservation_id": f"res-{run}-{i}"}, svc), 50)
    codes = Counter(r.status_code for r in rs)
    errors = Counter(r.json().get("error", {}).get("code") for r in rs if r.status_code != 200)
    nights = sql("SELECT night, availability_id FROM calendar_nights WHERE property_id=%s AND night < %s ORDER BY night", (pid, day(3)))
    winner = next((r.json()["data"]["availability_id"] for r in rs if r.status_code == 200), None)
    case1 = {"status_codes": dict(codes), "error_codes": dict(errors), "elapsed_s": round(time.perf_counter() - t0, 3),
             "nights_held": [str(n["night"]) for n in nights], "held_by_winner_only": {n["availability_id"] for n in nights} == {winner}}
    case1["passed"] = codes == {200: 1, 409: 49} and set(errors) == {"DATES_UNAVAILABLE"} and len(nights) == 3 and case1["held_by_winner_only"]
    report["fifty_reserves_same_nights"] = case1

    # 2. Two host tabs block overlapping ranges at once, both read the same version first
    q = c.post(f"{PROP}/properties/availability", headers=host,
               json={"property_id": pid, "action": "QUERY", "start_date": day(10), "end_date": day(20)})
    version = q.json()["data"].get("availability_version") if q.status_code == 200 else None
    bodies = [{"action": "BLOCK", "start_date": day(10), "end_date": day(14)},
              {"action": "BLOCK", "start_date": day(12), "end_date": day(16)}]
    if version is not None:
        for b in bodies:
            b["expected_version"] = version
    rs = race(lambda i: post(bodies[i], host), 2)
    case2 = {"query_status": q.status_code, "expected_version": version,
             "results": [{"range": f"{b['start_date']}..{b['end_date']}", "status": r.status_code,
                          "error": (r.json().get("error") or {}).get("code") if r.status_code >= 400 else None} for b, r in zip(bodies, rs)]}
    case2["passed"] = sorted(r.status_code for r in rs) == [201, 409]
    report["two_hosts_overlapping_blocks"] = case2

    # 3. The same reservation retried 10 times at once
    rid = f"res-{run}-retry"
    rs = race(lambda i: post({"action": "RESERVE", "start_date": day(30), "end_date": day(32), "reservation_id": rid}, svc), 10)
    held = sql("SELECT COUNT(*) AS n FROM availability_blocks WHERE property_id=%s AND status='ACTIVE' AND start_date=%s", (pid, day(30)))
    case3 = {"status_codes": dict(Counter(r.status_code for r in rs)), "active_blocks_for_range": held[0]["n"]}
    case3["passed"] = held[0]["n"] == 1 and all(r.status_code == 200 for r in rs)
    report["same_reservation_retried"] = case3

    ok = case1["passed"] and case2["passed"] and case3["passed"]
report["passed"] = ok
print(json.dumps(report, indent=2, default=str))
sys.exit(0 if ok else 1)
