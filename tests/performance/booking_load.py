"""JMeter load on POST /bookings/request (Kafka publish path), then worker drain time and rejected counts.

    .venv/bin/python tests/performance/booking_load.py --users 1,5,25 --seconds 30 --out ~/perf-results/booking
    .venv/bin/python tests/performance/booking_load.py --clean

Needs make up, make topics and the booking-service and booking-worker running. End to end time is the API's saved-request time to the worker's reservation insert. Requests use guest `guest-perf-load` and
the seeded `property-perf-*` listings (seed_properties.py). --clean removes that guest's reservations and keys.
Env: JWT_SECRET, MYSQL_HOST, MYSQL_PORT, BOOKING_DB_PASSWORD, JAVA_HOME.
"""
from __future__ import annotations

import argparse
import csv
import os
import shutil
import statistics
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pymysql

GUEST = "guest-perf-load"
PLAN = Path(__file__).parent / "jmeter" / "booking_request_load.jmx"


def db():
    e = os.environ
    return pymysql.connect(host=e.get("MYSQL_HOST", "127.0.0.1"), port=int(e.get("MYSQL_PORT", "3307")), user="booking_svc",
                           password=e.get("BOOKING_DB_PASSWORD", "dev_booking_pw"), database="booking_db", autocommit=True)


def one(sql: str, args=()):
    with db().cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def clean() -> None:
    conn = db()
    with conn.cursor() as cur:
        cur.execute("DELETE FROM reservation_status_history WHERE reservation_id IN (SELECT reservation_id FROM reservations WHERE guest_id=%s)", (GUEST,))
        cur.execute("DELETE FROM reservations WHERE guest_id=%s", (GUEST,))
        cur.execute("DELETE FROM api_idempotency WHERE actor_id=%s", (GUEST,))
    print("removed reservations of", GUEST)


def percentile(values: list[float], q: float) -> float:
    s = sorted(values)
    return s[max(0, min(len(s) - 1, int(round(q * len(s) + 0.5)) - 1))]


def summarize(jtl: Path) -> dict:
    rows = list(csv.DictReader(jtl.open()))
    el = [float(r["elapsed"]) for r in rows]
    ts = [int(r["timeStamp"]) for r in rows]
    span = (max(t + float(r["elapsed"]) for t, r in zip(ts, rows)) - min(ts)) / 1000
    bad = sum(1 for r in rows if r["success"] != "true")
    return {"requests": len(rows), "errors": bad, "rps": round(len(rows) / span, 1), "avg_ms": round(statistics.mean(el), 1),
            "p50_ms": percentile(el, .5), "p95_ms": percentile(el, .95), "p99_ms": percentile(el, .99)}


def end_to_end(jtl: Path) -> dict:
    stamps = [int(r["timeStamp"]) for r in csv.DictReader(jtl.open())]
    lo = datetime.fromtimestamp(min(stamps) / 1000, timezone.utc).replace(tzinfo=None) - timedelta(seconds=2)
    hi = datetime.fromtimestamp(max(stamps) / 1000, timezone.utc).replace(tzinfo=None) + timedelta(seconds=3)
    rows = one("SELECT a.created_at, r.booking_datetime FROM reservations r JOIN api_idempotency a "
               "ON r.idempotency_key = CONCAT('booking-request-', a.idem_key) AND a.actor_id = r.guest_id "
               "WHERE r.guest_id=%s AND a.created_at BETWEEN %s AND %s", (GUEST, lo, hi))
    delays = [(done - accepted).total_seconds() for accepted, done in rows]
    if not delays:
        return {}
    return {"e2e_requests": len(delays), "e2e_p50_s": round(percentile(delays, .5), 2),
            "e2e_p95_s": round(percentile(delays, .95), 2), "e2e_p99_s": round(percentile(delays, .99), 2),
            "e2e_max_s": round(max(delays), 2)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-port", default="8003")
    ap.add_argument("--users", default="1,5,25")
    ap.add_argument("--seconds", type=int, default=30)
    ap.add_argument("--properties", type=int, default=5000)
    ap.add_argument("--think-ms", type=int, default=0, help="pause after each request, per user")
    ap.add_argument("--out")
    ap.add_argument("--clean", action="store_true")
    a = ap.parse_args()
    if a.clean:
        clean()
        return
    out = Path(a.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    token = jwt.encode({"sub": GUEST, "role": "guest", "exp": datetime.now(timezone.utc) + timedelta(hours=3)},
                       os.environ["JWT_SECRET"], algorithm="HS256")
    ids = out / "property_ids.csv"
    ids.write_text("\n".join(f"property-perf-{i:05d}" for i in range(1, a.properties + 1)) + "\n")
    jmeter = shutil.which("jmeter") or "jmeter"
    results = []
    for users in [int(u) for u in a.users.split(",")]:
        before = one("SELECT COUNT(*) FROM reservations WHERE guest_id=%s", (GUEST,))[0][0]
        jtl = out / f"booking-{users}-results.jtl"
        dash = out / f"dashboard-booking-{users}"
        for p in (jtl, dash):
            shutil.rmtree(p) if p.is_dir() else p.unlink(missing_ok=True)
        subprocess.run([jmeter, "-n", "-t", str(PLAN), "-l", str(jtl), "-j", str(out / f"booking-{users}-jmeter.log"),
                        "-Jhost=127.0.0.1", f"-Jport={a.base_port}", f"-Jthreads={users}", f"-Jrampup={min(users, 5)}",
                        f"-Jduration={a.seconds}", f"-Jthink_ms={a.think_ms}", f"-Jtoken={token}", f"-Jproperty_ids={ids}"], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        res = summarize(jtl)
        sent = res["requests"] - res["errors"]
        t0 = time.time()
        while time.time() - t0 < 600:
            n = one("SELECT COUNT(*) FROM reservations WHERE guest_id=%s", (GUEST,))[0][0] - before
            if n >= sent:
                break
            time.sleep(1)
        res["users"], res["accepted"] = users, sent
        res["worker_rows_created"] = n
        res["worker_drain_s"] = round(time.time() - t0, 1)
        res.update(end_to_end(jtl))
        res["by_status"] = dict(one("SELECT status, COUNT(*) FROM reservations WHERE guest_id=%s GROUP BY status", (GUEST,)))
        results.append(res)
        subprocess.run([jmeter, "-g", str(jtl), "-o", str(dash)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(res)
    with (out / "booking_summary.csv").open("w", newline="") as f:
        cols = ["users", "requests", "accepted", "errors", "rps", "avg_ms", "p50_ms", "p95_ms", "p99_ms",
                "worker_rows_created", "worker_drain_s", "e2e_requests", "e2e_p50_s", "e2e_p95_s", "e2e_p99_s", "e2e_max_s"]
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(results)


if __name__ == "__main__":
    main()
