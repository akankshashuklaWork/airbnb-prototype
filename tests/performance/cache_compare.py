"""Verified search load measurements (JMeter by default, Locust optional); output must be outside the repository."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import platform
import shutil
import statistics
import subprocess
import sys
import time
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import httpx
from svgchart import line_chart

ROOT = Path(__file__).resolve().parents[2]


class BenchmarkError(ValueError):
    pass


def workloads(check_in: str) -> list[dict]:
    start = date.fromisoformat(check_in)
    return [
        {"city": "San Jose"},
        {"city": "San Francisco", "min_price": 80, "max_price": 250, "property_type": "APARTMENT"},
        {"city": "San Jose", "check_in": check_in, "check_out": (start + timedelta(days=3)).isoformat(), "guests": 2},
        {"amenities": ["wifi", "kitchen"], "min_rating": 4, "sort": "price_asc"},
        {"page": 3, "page_size": 20},
    ]


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate_response(status: int, payload: dict, header: str, mode: str, expected: dict | None = None) -> dict:
    if status != 200:
        raise BenchmarkError(f"HTTP {status}")
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise BenchmarkError("invalid response shape")
    page, meta = payload.get("page", {}), payload.get("meta", {})
    if not isinstance(page, dict) or any(type(page.get(k)) is not int for k in ("page", "page_size", "total")):
        raise BenchmarkError("invalid page shape")
    if page["page"] < 1 or not 1 <= page["page_size"] <= 50 or page["total"] < 0:
        raise BenchmarkError("invalid page shape")
    if len(payload["data"]) > page["page_size"] or any(
        not isinstance(row, dict) or not isinstance(row.get("property_id"), str) for row in payload["data"]
    ):
        raise BenchmarkError("invalid search row shape")
    if not isinstance(meta, dict):
        raise BenchmarkError("cache metadata missing")
    cache, strategy = meta.get("cache"), meta.get("strategy")
    if cache not in {"HIT", "MISS", "BYPASS"} or header != cache:
        raise BenchmarkError("cache metadata missing or X-Cache disagrees")
    allowed = {"HIT": {"cached"}, "MISS": {"cached", "mysql_indexed"}, "BYPASS": {"mysql_indexed", "mysql_no_index"}}
    if strategy not in allowed[cache]:
        raise BenchmarkError("cache strategy disagrees")
    if mode == "uncached" and (cache, strategy) != ("BYPASS", "mysql_indexed"):
        raise BenchmarkError("uncached endpoint did not prove BYPASS/mysql_indexed")
    if mode == "noindex" and (cache, strategy) != ("BYPASS", "mysql_no_index"):
        raise BenchmarkError("no-index endpoint did not prove BYPASS/mysql_no_index (start it with SEARCH_IGNORE_INDEXES=1)")
    if mode == "cached" and cache == "BYPASS":
        raise BenchmarkError("blocked_on_us15: cached endpoint returned BYPASS")
    # Trace IDs vary per request; retain every result/page field, including order and prices.
    result = {k: v for k, v in payload.items() if k not in {"trace_id", "meta"}}
    extra_meta = {k: v for k, v in meta.items() if k not in {"cache", "strategy", "took_ms"}}
    if extra_meta:
        result["meta"] = extra_meta
    if expected is not None and result != expected:
        raise BenchmarkError("result changed for the same workload/dataset")
    return result


def search(client, body, mode, expected=None):
    started = time.perf_counter()
    response = client.post("/properties/search", json=body)
    elapsed = (time.perf_counter() - started) * 1000
    payload = response.json()
    result = validate_response(response.status_code, payload, response.headers.get("X-Cache", ""), mode, expected)
    return result, payload["meta"]["cache"], elapsed


def snapshot(client, mode) -> dict:
    rows, total = [], None
    for page in range(1, 1001):
        result, _, _ = search(client, {"page": page, "page_size": 50}, mode)
        if total is None:
            total = result["page"]["total"]
        if result["page"]["total"] != total:
            raise BenchmarkError("dataset changed while reading catalog")
        rows.extend(result["data"])
        if len(rows) >= total:
            if len(rows) != total or len({r["property_id"] for r in rows}) != total:
                raise BenchmarkError("incomplete or duplicate catalog rows")
            return {"count": total, "sha256": digest(sorted(rows, key=lambda r: r["property_id"])),
                    "scope": "all public ACTIVE search rows; availability checked by fixed dated workload"}
        if not result["data"]:
            break
    raise BenchmarkError("catalog pagination incomplete (maximum 50,000 public listings)")


def summarize(rows: list[dict], elapsed: float) -> dict:
    values = sorted(float(r["latency_ms"]) for r in rows)
    counts = {s: sum(r["cache"] == s and not r["error"] for r in rows) for s in ("HIT", "MISS", "BYPASS")}
    eligible = counts["HIT"] + counts["MISS"]
    errors = sum(bool(r["error"]) for r in rows)
    return {"requests": len(rows), "errors": errors, "error_rate": errors / len(rows) if rows else None,
            "rps": len(rows) / elapsed if elapsed > 0 else None,
            "avg_ms": statistics.fmean(values) if values else None,
            **{f"p{p}_ms": values[max(0, math.ceil(len(values) * p / 100) - 1)] if values else None for p in (50, 95, 99)},
            "max_ms": max(values) if values else None, **counts,
            "hit_ratio": counts["HIT"] / eligible if eligible else None}


def compare(runs: list[dict]) -> list[dict]:
    """Every mode against the indexed uncached baseline, per load level: >1 speedup means faster than the baseline."""
    levels = {run["mode"]: run["levels"] for run in runs}
    rows = []
    for mode in ("noindex", "cached"):
        for base, other in zip(levels["uncached"], levels.get(mode, []), strict=False):
            rows.append({"mode": mode, "users": base["users"], "p50_speedup": base["p50_ms"] / other["p50_ms"],
                         "p95_speedup": base["p95_ms"] / other["p95_ms"], "throughput_ratio": other["rps"] / base["rps"]})
    return rows


def assert_comparable(first: dict, second: dict) -> None:
    if first["workload_hash"] != second["workload_hash"] or first["dataset"] != second["dataset"]:
        raise BenchmarkError("dataset or workload differs; comparison refused")


def output_directory(path) -> Path:
    out = Path(path).expanduser().resolve()
    if out == ROOT or ROOT in out.parents:
        raise BenchmarkError("--out must be outside the repository")
    out.mkdir(parents=True, exist_ok=True)
    return out


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def write_csv(path, rows, fields=None):
    with Path(path).open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def process_sample(process, elapsed):
    return {"elapsed_s": elapsed, "cpu_percent": process.cpu_percent(interval=None),
            "rss_bytes": process.memory_info().rss, "error": ""}

JMETER_DIR = Path(__file__).resolve().with_name("jmeter")
JMETER_JAVA_HOMES = ["/opt/homebrew/opt/openjdk@21", "/opt/homebrew/opt/openjdk", "/usr/local/opt/openjdk@21",
                     "/usr/local/opt/openjdk"]


def jmeter_command(args) -> str:
    found = args.jmeter if shutil.which(args.jmeter) else None
    if not found:
        raise BenchmarkError(f"JMeter not found ({args.jmeter!r}); install Apache JMeter 5.6+ or pass --jmeter PATH")
    return found


def jmeter_environment() -> dict:
    """JMeter needs a real JDK; on macOS /usr/bin/java is only a stub, so look at the usual Homebrew locations."""
    env = dict(os.environ)
    if not env.get("JAVA_HOME"):
        home = next((h for h in JMETER_JAVA_HOMES if (Path(h) / "bin" / "java").exists()), None)
        if home:
            env["JAVA_HOME"] = home
            env["PATH"] = f"{home}/bin{os.pathsep}{env.get('PATH', '')}"
    return env


def properties_text(values: dict) -> str:
    """A JMeter properties file. Values here are single-line JSON or numbers, so no escaping is needed."""
    for key, value in values.items():
        if "\n" in str(value) or "\\" in str(value):
            raise BenchmarkError(f"property {key} cannot be written to a properties file safely")
    return "".join(f"{key}={value}\n" for key, value in values.items())


def jtl_rows(path: Path, reference: dict) -> tuple[list[dict], float]:
    """Convert a JMeter CSV results file to the rows summarize() expects.

    `reference` maps workload number -> digest of its answer. The first run fills it in; every later response must
    match, so a result that changed for the same workload is an error here exactly as it is for the Locust runner.
    """
    with path.open(newline="") as stream:
        records = list(csv.DictReader(stream))
    if not records:
        return [], 0.0
    first = min(int(r["timeStamp"]) for r in records)
    last = max(int(r["timeStamp"]) + int(r["elapsed"]) for r in records)
    rows = []
    for record in sorted(records, key=lambda r: int(r["timeStamp"])):
        workload = int(record["label"].rsplit(" ", 1)[-1])
        error = "" if record["success"] == "true" else (record["failureMessage"] or record["responseMessage"] or "failed")
        answer = record.get("digest", "")
        if not error and answer:
            if reference.setdefault(workload, answer) != answer:
                error = "result changed for the same workload/dataset"
        rows.append({"elapsed_s": (int(record["timeStamp"]) - first) / 1000, "workload": str(workload),
                     "latency_ms": record["elapsed"], "status": record["responseCode"], "cache": record.get("cache", ""),
                     "strategy": record.get("strategy", ""), "error": error})
    return rows, (last - first) / 1000


def start_jmeter(base, mode, users, args, out, bodies):
    from urllib.parse import urlsplit
    target = urlsplit(base)
    if target.scheme != "http" or not target.hostname:
        raise BenchmarkError("the JMeter plan speaks plain http to a host:port base URL")
    jtl = out / f"{mode}-{users}-results.jtl"
    properties = out / f"{mode}-{users}-jmeter.properties"
    values = {"host": target.hostname, "port": target.port or 80, "threads": users, "rampup": 0,
              "duration": args.seconds, "timeout_ms": int(args.timeout * 1000), "mode": mode,
              "validator": JMETER_DIR / "validate_search.groovy", "sample_variables": "cache,strategy,digest",
              **{f"body{i + 1}": json.dumps(body, separators=(",", ":")) for i, body in enumerate(bodies)}}
    properties.write_text(properties_text(values))
    command = [jmeter_command(args), "-n", "-t", str(JMETER_DIR / "search_load.jmx"), "-q", str(properties),
               "-l", str(jtl), "-j", str(out / f"{mode}-{users}-jmeter.log")]
    return command, jtl, jmeter_environment()


def run_load(base, mode, users, args, out, bodies, expected, reference=None):
    raw = out / f"{mode}-{users}-requests.csv"
    timing = out / f"{mode}-{users}-timing.json"
    jmeter = args.driver == "jmeter"
    if jmeter:
        command, jtl, env = start_jmeter(base, mode, users, args, out, bodies)
    else:
        config = out / f"{mode}-{users}-config.json"
        write_json(config, {"mode": mode, "bodies": bodies, "expected": expected,
                            "raw": str(raw), "timing": str(timing), "timeout": args.timeout})
    pid = {"cached": args.cached_pid, "noindex": args.noindex_pid}.get(mode, args.pid)
    process, resource_error, samples = None, None, []
    if pid:
        import psutil
        try:
            process = psutil.Process(pid)
            process.cpu_percent(interval=None)  # Prime the delta; the first value is meaningless.
        except psutil.Error as exc:
            resource_error = str(exc)
    if not jmeter:
        env = {**os.environ, "SEARCH_BENCH_CONFIG": str(config)}
        command = [sys.executable, "-m", "locust", "-f", str(Path(__file__).with_name("locustfile.py")),
                   "--headless", "--host", base, "--users", str(users), "--spawn-rate", str(users),
                   "--run-time", f"{args.seconds}s", "--stop-timeout", str(args.timeout + 1), "--only-summary"]
    started = time.monotonic()
    with (out / f"{mode}-{users}-{args.driver}.log").open("w") as log:
        child = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            while child.poll() is None:
                time.sleep(args.sample_interval)
                if process is not None:
                    try:
                        samples.append(process_sample(process, time.monotonic() - started))
                    except psutil.Error as exc:
                        resource_error = str(exc)
                        samples.append({"elapsed_s": time.monotonic() - started, "cpu_percent": None,
                                        "rss_bytes": None, "error": resource_error})
                        process = None
                if time.monotonic() - started > args.seconds + args.timeout + 30:
                    raise BenchmarkError(f"owned {args.driver} subprocess exceeded time limit")
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=10)
    write_csv(out / f"{mode}-{users}-resources.csv", samples,
              ["elapsed_s", "cpu_percent", "rss_bytes", "error"])
    if jmeter:
        if not jtl.exists():
            raise BenchmarkError(f"JMeter did not produce measurements; see {mode}-{users}-jmeter.log")
        rows, elapsed = jtl_rows(jtl, reference if reference is not None else {})
        write_csv(raw, rows, ["elapsed_s", "workload", "latency_ms", "status", "cache", "strategy", "error"])
        write_json(timing, {"elapsed_s": elapsed})
    else:
        if not raw.exists() or not timing.exists():
            raise BenchmarkError(f"Locust did not produce measurements; see {mode}-{users}-locust.log")
        with raw.open() as stream:
            rows = list(csv.DictReader(stream))
        elapsed = json.loads(timing.read_text())["elapsed_s"]
    result = {"mode": mode, "users": users, "elapsed_s": elapsed, **summarize(rows, elapsed)}
    valid_samples = [s for s in samples if not s["error"]]
    result.update(cpu_avg_percent=statistics.fmean(s["cpu_percent"] for s in valid_samples) if valid_samples else None,
                  rss_peak_bytes=max((s["rss_bytes"] for s in valid_samples), default=None),
                  resource_status=resource_error or ("measured" if valid_samples else "unavailable: no --pid"))
    result["driver"] = args.driver
    result["load_exit_code"] = child.returncode
    result["workload_counts"] = {str(i): sum(r["workload"] == str(i) for r in rows) for i in range(1, 6)}
    return result


def invalidation_result(measure):
    try:
        return {"status": "measured", "measurements": measure()}
    except (BenchmarkError, httpx.HTTPError, ValueError, KeyError) as exc:
        return {"status": "unavailable", "reason": str(exc), "measurements": None}


def measure_invalidation(client, check_in, token):
    """Only mutate a property created by this call; never accept an existing property ID."""
    headers = {"Authorization": f"Bearer {token}"}
    city = f"bench-{uuid.uuid4().hex}"
    fixture = {"title": "Temporary cache benchmark", "description": "Task-owned benchmark fixture",
               "property_type": "APARTMENT", "address_line": "1 Test Lane", "city": city, "state": "CA",
               "capacity": 2, "bedrooms": 1, "bathrooms": 1, "nightly_price": 101}
    response = client.post("/properties/create", json=fixture, headers=headers)
    response.raise_for_status()
    property_id = response.json()["data"]["property_id"]
    measurements, block_id = [], None
    control_query = {"city": "San Jose"}

    def fresh_after(path, update, query, correct):
        nonlocal block_id
        before, _, _ = search(client, query, "cached")
        _, status, _ = search(client, query, "cached", before)
        if status != "HIT":
            raise BenchmarkError("fixture search did not warm to HIT")
        started = time.perf_counter()
        response = client.post(path, json=update, headers=headers)
        response.raise_for_status()
        if update.get("action") == "BLOCK":
            block_id = response.json()["data"]["availability_id"]
        update_ms = (time.perf_counter() - started) * 1000
        result, cache, miss_ms = search(client, query, "cached")
        fresh_ms = (time.perf_counter() - started) * 1000
        if cache != "MISS" or not correct(result):
            raise BenchmarkError("update did not produce a fresh MISS; invalidation cost unavailable")
        _, cache, hit_ms = search(client, query, "cached", result)
        if cache != "HIT":
            raise BenchmarkError("fresh result did not become HIT")
        search(client, control_query, "cached", control)
        measurements.append({"operation": path.rsplit("/", 1)[-1], "update_http_ms": update_ms,
                             "update_to_fresh_ms": fresh_ms, "next_miss_ms": miss_ms, "next_hit_ms": hit_ms})
        return response.json()["data"]

    try:
        control, _, _ = search(client, control_query, "cached")
        fresh_after("/properties/update", {"property_id": property_id, "nightly_price": 102}, {"city": city},
                    lambda result: len(result["data"]) == 1 and result["data"][0]["nightly_price"] == 102)
        end = (date.fromisoformat(check_in) + timedelta(days=3)).isoformat()
        fresh_after("/properties/availability", {"action": "BLOCK", "property_id": property_id,
                           "start_date": check_in, "end_date": end},
                           {"city": city, "check_in": check_in, "check_out": end}, lambda result: result["data"] == [])
        return measurements
    finally:
        try:
            if block_id:
                response = client.post("/properties/availability", json={"action": "UNBLOCK", "property_id": property_id,
                                       "availability_id": block_id}, headers=headers)
                response.raise_for_status()
        finally:
            response = client.post("/properties/delete", json={"property_id": property_id}, headers=headers)
            response.raise_for_status()


def parser():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--driver", choices=["jmeter", "locust"], default="jmeter",
                    help="load generator: Apache JMeter (default, tests/performance/jmeter) or the earlier Locust runner")
    ap.add_argument("--jmeter", default="jmeter", help="JMeter executable (needs a real JDK; see JAVA_HOME)")
    ap.add_argument("--base", required=True, help="Actual uncached endpoint (must return BYPASS)")
    ap.add_argument("--cached-base", help="Optional actual cache-enabled endpoint; never inferred from speed")
    ap.add_argument("--check-in", required=True, help="Fixed ISO date reused by every mode")
    ap.add_argument("--out", required=True, help="External evidence directory (outside this repository)")
    ap.add_argument("--users", default="1,5,10")
    ap.add_argument("--seconds", type=int, default=10)
    ap.add_argument("--timeout", type=float, default=10)
    ap.add_argument("--pid", type=int, help="Uncached service PID on this machine; samples only this process")
    ap.add_argument("--cached-pid", type=int, help="Cached service PID on this machine")
    ap.add_argument("--noindex-base", help="Optional uncached endpoint started with SEARCH_IGNORE_INDEXES=1 (R-9.5 control)")
    ap.add_argument("--noindex-pid", type=int, help="No-index service PID on this machine")
    ap.add_argument("--sample-interval", type=float, default=0.5)
    ap.add_argument("--service-config", required=True, help="Non-secret configuration description, DB/cache mode and workers")
    ap.add_argument("--colocation", required=True, choices=["same-machine", "remote-service"])
    ap.add_argument("--invalidation", action="store_true", help="Create/update/delete a dedicated fixture on cached endpoint")
    return ap


def main(argv=None):
    args = parser().parse_args(argv)
    out = output_directory(args.out)
    metadata = {"status": "running", "when": datetime.now(UTC).isoformat(), "runs": [], "comparison": None}
    try:
        users = [int(value) for value in args.users.split(",")]
        if not users or min(users) < 1 or args.seconds < 1 or args.timeout <= 0 or args.sample_interval < 0.1:
            raise BenchmarkError("users/seconds/timeout must be positive; sampling interval must be >= 0.1s")
        bodies = workloads(args.check_in)
        if date.fromisoformat(args.check_in) < date.today():
            raise BenchmarkError("fixed check-in date must not be in the past")
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        metadata.update(driver=args.driver, workload=bodies, workload_hash=digest(bodies), users=users, seconds=args.seconds,
                        source_revision=revision,
                        source_dirty=bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)),
                        runner_sha256=digest(Path(__file__).read_text()),
                        service_config=args.service_config, colocation=args.colocation,
                        machine={"platform": platform.platform(), "python": platform.python_version(), "cpus": os.cpu_count()},
                        resources={"method": "psutil process CPU delta and resident set bytes; first CPU sample discarded",
                                   "interval_s": args.sample_interval, "scope": "exact supplied PID only, excluding DB/Redis/children",
                                   "window": f"{args.driver} subprocess lifetime, including startup and graceful shutdown",
                                   "cpu_unit": "percent of one logical CPU, may exceed 100", "pid": args.pid,
                                   "cached_pid": args.cached_pid, "noindex_pid": args.noindex_pid},
                        invalidation={"status": "unavailable", "reason": "not requested or cache not available", "measurements": None})
        baseline, expected, reference = None, None, {}
        modes = [("uncached", args.base)] + ([("noindex", args.noindex_base)] if args.noindex_base else []) \
            + ([("cached", args.cached_base)] if args.cached_base else [])
        for mode, base in modes:
            with httpx.Client(base_url=base, timeout=args.timeout) as client:
                run = {"mode": mode, "endpoint": base, "workload_hash": digest(bodies), "preflight": []}
                # Probe workloads first: an uncached service cannot masquerade as a cached catalog.
                observed = []
                for i, body in enumerate(bodies):
                    result, cache, elapsed = search(client, body, mode, expected[i] if expected else None)
                    observed.append(result)
                    run["preflight"].append({"workload": i + 1, "cache": cache, "latency_ms": elapsed})
                    _, warm, _ = search(client, body, mode, result)
                    if mode == "cached" and warm != "HIT":
                        raise BenchmarkError("blocked_on_us15: cache failed to produce warm HIT")
                run["dataset"] = snapshot(client, mode)
                run["result_hashes"] = [digest(result) for result in observed]
                run["cold_miss_ms"] = [r["latency_ms"] for r in run["preflight"] if r["cache"] == "MISS"] or None
                if baseline:
                    assert_comparable(baseline, run)
                else:
                    baseline, expected = run, observed
                metadata["runs"].append(run)
                run["levels"] = [run_load(base, mode, count, args, out, bodies, expected, reference) for count in users]
                if snapshot(client, mode) != run["dataset"]:
                    raise BenchmarkError("dataset changed during load; comparison refused")
                for body, result in zip(bodies, expected, strict=True):
                    search(client, body, mode, result)
                if any(r["errors"] or not r["requests"] or r["load_exit_code"] for r in run["levels"]):
                    raise BenchmarkError(f"load contained failed requests; see raw CSV and the {args.driver} logs")
                if mode == "cached" and any(r["HIT"] == 0 for r in run["levels"]):
                    raise BenchmarkError("blocked_on_us15: measured load did not observe HIT")
                if mode == "cached" and args.invalidation:
                    token = os.environ.get("PERF_HOST_TOKEN")
                    metadata["invalidation"] = invalidation_result(lambda token=token: measure_invalidation(client, args.check_in, token)) if token else {
                        "status": "unavailable", "reason": "PERF_HOST_TOKEN not supplied", "measurements": None}
        metadata["comparison"] = compare(metadata["runs"]) or None
        metadata["status"] = "complete" if args.cached_base or args.noindex_base else "uncached_baseline_only"
        metadata["cache_dependency"] = None if args.cached_base else "blocked_on_us15: no cached endpoint requested"
    except (BenchmarkError, httpx.HTTPError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        metadata.update(status="blocked" if "blocked_on_us15" in str(exc) else "failed", reason=str(exc), comparison=None)
    finally:
        levels = [level for run in metadata["runs"] for level in run.get("levels", [])]
        if levels:
            write_csv(out / "summary.csv", [{k: v for k, v in level.items() if k != "workload_counts"} for level in levels])
            for title, filename, keys, unit in [("Search latency", "latency.svg", ["p50_ms", "p95_ms", "p99_ms"], "milliseconds"),
                                                ("Search throughput", "throughput.svg", ["rps"], "requests per second")]:
                series = {f"{mode} {key}": [(r["users"], r[key]) for r in levels if r["mode"] == mode and r[key] is not None]
                          for mode in {r["mode"] for r in levels} for key in keys}
                line_chart(str(out / filename), title, "virtual users", unit, series)
        write_json(out / "metadata.json", metadata)
    print(json.dumps({"status": metadata["status"], "reason": metadata.get("reason"), "output": str(out)}))
    return 0 if metadata["status"] in {"complete", "uncached_baseline_only"} else 2


if __name__ == "__main__":
    sys.exit(main())
