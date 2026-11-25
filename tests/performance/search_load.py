"""Search under increasing concurrency (REQ-PERF-01): POST /properties/search with 1, 5, 10, 25, 50, 100 virtual users.

    .venv/bin/python tests/performance/seed_properties.py --count 2000          # the data set
    (start property-service on :8002, see tests/performance/README.md)
    .venv/bin/python tests/performance/search_load.py --out docs/evidence/perf/search

Each virtual user is a thread with its own keep-alive connection and repeats a fixed mix of five different searches (city;
city+price+type; city+dates+guests; two amenities+rating, cheapest first; everything, page 3), with no pause between
requests (a closed loop). For every level it writes requests, errors, throughput and avg/p50/p95/p99/max latency to
search_load.csv, the setup to search_load.json and two graphs (SVG). Latency is measured by the client, so it includes
the client's own CPU: the load generator and the service run on the same machine.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import statistics
import threading
import time
from datetime import date, timedelta

import httpx
from svgchart import line_chart

BASE = "http://127.0.0.1:8002"


def workloads() -> list[dict]:
    d = date.today() + timedelta(days=14)
    return [
        {"city": "San Jose"},
        {"city": "San Francisco", "min_price": 80, "max_price": 250, "property_type": "APARTMENT"},
        {"city": "San Jose", "check_in": d.isoformat(), "check_out": (d + timedelta(days=3)).isoformat(), "guests": 2},
        {"amenities": ["wifi", "kitchen"], "min_rating": 4, "sort": "price_asc"},
        {"page": 3, "page_size": 20},
    ]


def percentile(sorted_ms: list[float], p: float) -> float:
    return sorted_ms[min(len(sorted_ms) - 1, max(0, round(p / 100 * len(sorted_ms)) - 1))]


def run_level(base: str, users: int, seconds: float) -> dict:
    bodies = workloads()
    lat: list[float] = []
    errors = 0
    lock = threading.Lock()
    stop = time.monotonic() + seconds

    def user(n: int) -> None:
        nonlocal errors
        mine, bad, i = [], 0, n
        with httpx.Client(base_url=base, timeout=15) as client:
            while time.monotonic() < stop:
                t0 = time.perf_counter()
                try:
                    ok = client.post("/properties/search", json=bodies[i % len(bodies)]).status_code == 200
                except httpx.HTTPError:
                    ok = False
                mine.append((time.perf_counter() - t0) * 1000)
                bad += not ok
                i += 1
        with lock:
            lat.extend(mine)
            errors += bad

    started = time.monotonic()
    threads = [threading.Thread(target=user, args=(n,)) for n in range(users)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    took = time.monotonic() - started
    lat.sort()
    return {"users": users, "requests": len(lat), "errors": errors, "error_rate": round(errors / max(len(lat), 1), 4),
            "rps": round(len(lat) / took, 1), "avg_ms": round(statistics.fmean(lat), 1), "p50_ms": round(percentile(lat, 50), 1),
            "p95_ms": round(percentile(lat, 95), 1), "p99_ms": round(percentile(lat, 99), 1), "max_ms": round(lat[-1], 1)}


def per_workload(base: str, repeats: int = 40) -> list[dict]:
    """One user, each of the five searches on its own: how long the client waits, and how much of that the service says
    it spent on the database query (the `meta.took_ms` it returns)."""
    rows = []
    with httpx.Client(base_url=base, timeout=15) as client:
        for n, body in enumerate(workloads(), 1):
            client_ms, server_ms = [], []
            for _ in range(repeats):
                t0 = time.perf_counter()
                reply = client.post("/properties/search", json=body).json()
                client_ms.append((time.perf_counter() - t0) * 1000)
                server_ms.append(reply["meta"]["took_ms"])
            rows.append({"workload": n, "request": json.dumps(body), "client_p50_ms": round(statistics.median(client_ms), 1),
                         "service_query_p50_ms": round(statistics.median(server_ms), 1), "total_matches": reply["page"]["total"]})
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--users", default="1,5,10,25,50,100")
    ap.add_argument("--seconds", type=float, default=15)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    probe = httpx.post(f"{args.base}/properties/search", json={"page_size": 1}, timeout=15).json()
    rows = []
    for users in (int(u) for u in args.users.split(",")):
        row = run_level(args.base, users, args.seconds)
        rows.append(row)
        print(row, flush=True)
    breakdown = per_workload(args.base)
    for row in breakdown:
        print(row, flush=True)
    with open(f"{args.out}/search_workloads.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(breakdown[0]))
        w.writeheader()
        w.writerows(breakdown)
    with open(f"{args.out}/search_load.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with open(f"{args.out}/search_load.json", "w") as f:
        json.dump({"when": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "seconds_per_level": args.seconds,
                   "active_listings_matching_no_filter": probe["page"]["total"], "workload": workloads(),
                   "machine": {"platform": platform.platform(), "python": platform.python_version(), "cpus": os.cpu_count()},
                   "note": "service: uvicorn, one worker, no cache (US-15 not built); MySQL 8 in Docker; client on the same machine"},
                  f, indent=2)
    line_chart(f"{args.out}/throughput.svg", "Search throughput", "virtual users", "requests per second",
               {"throughput": [(r["users"], r["rps"]) for r in rows]})
    line_chart(f"{args.out}/latency.svg", "Search latency", "virtual users", "milliseconds",
               {"p50": [(r["users"], r["p50_ms"]) for r in rows], "p95": [(r["users"], r["p95_ms"]) for r in rows],
                "p99": [(r["users"], r["p99_ms"]) for r in rows]})
