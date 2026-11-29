"""US-16: what the Kafka cache-invalidation safety net costs end to end (ADR-006, US-15 part 2).

For one dedicated fixture listing in a city nobody else uses, every price update bumps that city's search namespace
twice: once by property-service right after its commit, and once more by the `property-cache-invalidator` worker after
property.updated has gone outbox -> property-relay -> Kafka -> worker. This script times both, per update:

    update_http_ms   the update request, including the service's own bump (checked: it is visible when the call returns)
    worker_lag_ms    from the update returning until the worker's bump is visible in Redis. If the service's own bump
                     were ever lost, this is how long a search could still be served from the old cache entry.

Needs the full stack with Redis and Kafka: `make up && make topics && make services-up` (property-service, property-relay
and cache-invalidator are all started by scripts/run_services.sh). The host token comes from PERF_HOST_TOKEN, never from
the command line or the output. Output must be outside the repository.

    PERF_HOST_TOKEN=... .venv/bin/python tests/performance/invalidator_latency.py \\
        --base http://127.0.0.1:8002 --updates 30 --out "$HOME/code/agent_outputs/airbnb-performance/invalidator"
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("property_search_cache",
                                               ROOT / "services" / "property-service" / "app" / "cache.py")
search_cache = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(search_cache)  # the service's own city_slot: the script reads exactly the key it bumps


class MeasureError(RuntimeError):
    pass


def wait_for(read: Callable[[], int], target: int, timeout: float, clock=time.perf_counter, sleep=time.sleep,
             poll: float = 0.001) -> float:
    """Poll until read() >= target; returns the clock value when it was first seen. Raises after `timeout` seconds."""
    deadline = clock() + timeout
    while True:
        now = clock()
        if read() >= target:
            return now
        if now > deadline:
            raise MeasureError(f"namespace did not reach {target} within {timeout}s: is the cache-invalidator worker "
                               "(and property-relay, Kafka) running?")
        sleep(poll)


def percentile(values: list[float], p: int) -> float:
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * p / 100) - 1)]


def summarize(rows: list[dict]) -> dict:
    out = {"updates": len(rows)}
    for key in ("update_http_ms", "worker_lag_ms"):
        values = [r[key] for r in rows]
        out[key] = {"p50": percentile(values, 50), "p95": percentile(values, 95), "max": max(values),
                    "mean": statistics.fmean(values)}
    return out


def measure(client, read_ns: Callable[[str], int], *, updates: int, timeout: float, clock=time.perf_counter,
            sleep=time.sleep) -> tuple[list[dict], str]:
    """Creates, updates and deletes ONE listing that this call made; never touches an existing property."""
    city = f"bench-inval-{uuid.uuid4().hex[:12]}"
    slot = search_cache.city_slot(city)

    def ns() -> int:
        return read_ns(f"search:ns:{slot}")

    response = client.post("/properties/create", json={
        "title": "Temporary invalidation benchmark", "description": "Task-owned benchmark fixture",
        "property_type": "APARTMENT", "address_line": "1 Test Lane", "city": city, "state": "CA", "capacity": 2,
        "bedrooms": 1, "bathrooms": 1, "nightly_price": 100, "status": "ACTIVE"})
    response.raise_for_status()
    property_id = response.json()["data"]["property_id"]
    rows: list[dict] = []
    try:
        # The create is bumped twice too (service, then worker): proves the whole chain works before timing anything.
        wait_for(ns, 2, timeout, clock, sleep)
        for i in range(1, updates + 1):
            before = ns()
            started = clock()
            response = client.post("/properties/update", json={"property_id": property_id, "nightly_price": 100 + i})
            response.raise_for_status()
            returned = clock()
            if ns() < before + 1:
                raise MeasureError("property-service's own bump was not visible when the update returned")
            seen = wait_for(ns, before + 2, timeout, clock, sleep)
            rows.append({"update": i, "update_http_ms": (returned - started) * 1000,
                         "worker_lag_ms": (seen - returned) * 1000})
        return rows, property_id
    finally:
        client.post("/properties/delete", json={"property_id": property_id}).raise_for_status()


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", required=True, help="property-service with Redis enabled")
    ap.add_argument("--redis-url", default=os.environ.get("REDIS_URL", "redis://127.0.0.1:6380/0"))
    ap.add_argument("--updates", type=int, default=30)
    ap.add_argument("--timeout", type=float, default=15, help="seconds to wait for each bump")
    ap.add_argument("--out", required=True, help="directory outside this repository")
    args = ap.parse_args(argv)
    out = Path(args.out).expanduser().resolve()
    if out == ROOT or ROOT in out.parents:
        raise SystemExit("--out must be outside the repository")
    token = os.environ.get("PERF_HOST_TOKEN")
    if not token:
        raise SystemExit("set PERF_HOST_TOKEN to a host's access token (a dedicated test host)")
    if args.updates < 1:
        raise SystemExit("--updates must be at least 1")
    import httpx
    import redis

    out.mkdir(parents=True, exist_ok=True)
    r = redis.Redis.from_url(args.redis_url, decode_responses=True)
    metadata = {"when": datetime.now(UTC).isoformat(), "base": args.base, "updates": args.updates,
                "source_revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                "machine": {"platform": platform.platform(), "python": platform.python_version(), "cpus": os.cpu_count()},
                "note": "property-relay polls the outbox every 0.2 s when idle (platform_kit/outbox.py), so worker_lag_ms "
                        "includes up to one poll interval by design."}
    try:
        with httpx.Client(base_url=args.base, timeout=10, headers={"Authorization": f"Bearer {token}"}) as client:
            rows, property_id = measure(client, lambda key: int(r.get(key) or 0), updates=args.updates,
                                        timeout=args.timeout)
        metadata.update(status="measured", fixture=property_id, summary=summarize(rows))
        (out / "invalidator_latency.csv").write_text(
            "update,update_http_ms,worker_lag_ms\n"
            + "".join(f"{x['update']},{x['update_http_ms']:.2f},{x['worker_lag_ms']:.2f}\n" for x in rows))
    except (MeasureError, httpx.HTTPError, redis.RedisError) as exc:
        metadata.update(status="unavailable", reason=f"{type(exc).__name__}: {exc}")
    (out / "invalidator_latency.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps({k: metadata.get(k) for k in ("status", "reason", "summary")}, indent=2))
    return 0 if metadata["status"] == "measured" else 2


if __name__ == "__main__":
    sys.exit(main())
