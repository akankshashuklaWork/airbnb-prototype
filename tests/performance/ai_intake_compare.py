"""Four configurations of the AI request intake path under JMeter (100 users): B, B+S, B+S+K, B+S+K+Other.

    .venv/bin/python tests/performance/ai_intake_compare.py --out ~/perf-results/four-configs [--users 100 --seconds 300]
    .venv/bin/python tests/performance/ai_intake_compare.py --clean     # removes the test guest's AI tasks, restores services

The workload is POST /ai/requests followed by polling GET /ai/tasks/{id} until the parser stage (parse plus property pool)
ends; a round trip is counted only when it ends, as a success if the parser completed.
Round trips cut off by the end of the test are not counted (their threads never reach the final sampler). The task timeout is raised to 900 s for every
configuration (the default of 60 s would cut off queued requests and measure the timeout), and the models are warmed first.
The parser's model timeout (8 s) and its harness deadline (20 s) are raised too, because qwen3:8b on a CPU takes 20 s or more
per parse; with the defaults every parse falls back to the rules and the semantic cache is never used. Configurations, all by environment and process count:
  B            one parser consumer, no semantic cache, property search without Redis
  B+S          SEMANTIC_CACHE=1 on the parser
  B+S+K        three parser consumers in one Kafka consumer group (ai.requests has three partitions)
  B+S+K+Other  three recorder consumers in one consumer group (the recorder writes task status; its Kafka lag stayed at 0)
  B+S+K+Fast   three parsers, and after the cache is warmed a parser timeout of 8 s, so a cache miss falls back to the
               rules instead of holding a parser for up to 150 s (config id BSKF; not yet measured cleanly)
  B+S+K+Redis  tried as the "other" optimization first: Redis on the property search the pool lookup calls (no gain)
Needs the stack up (make up, make topics, scripts/run_services.sh up), Ollama with the parser model and nomic-embed-text,
and seeded listings (seed_properties.py). The semantic cache is warmed once with each distinct request before B+S.
Env: JWT_SECRET, MONGO_URL, MONGO_DB, JAVA_HOME. Output goes outside the repository.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import jwt

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).parent))
from semantic_cache_bench import BASE, REWORDED  # noqa: E402

PLAN = Path(__file__).parent / "jmeter" / "ai_intake_load.jmx"
COMPLETED = "AI request completed"
GUEST = "guest-perf-intake"
RUN = ROOT / ".run"
PY = ROOT / ".venv" / "bin" / "python"
BENCH_REDIS = "redis://localhost:6380/6"
CONFIGS = [
    ("B", "Baseline", {"semantic": False, "parsers": 1, "redis": False}),
    ("BS", "SemanticCache", {"semantic": True, "parsers": 1, "redis": False}),
    ("BSK", "ThreeConsumers", {"semantic": True, "parsers": 3, "redis": False}),
    ("BSKR", "RedisSearchCache", {"semantic": True, "parsers": 3, "redis": True}),
    ("BSKO", "ThreeRecorders", {"semantic": True, "parsers": 3, "redis": False, "recorders": 3}),
    ("BSKF", "FastFallback", {"semantic": True, "parsers": 3, "redis": False, "fast_fallback": True}),
]


def dotenv() -> dict[str, str]:
    values = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    return values


def child_env(env: dict[str, str], **extra: str) -> dict[str, str]:
    libs = ":".join(str(ROOT / "shared" / lib / "src") for lib in ("event-contracts", "platform", "api-contract"))
    return {**os.environ, **env, "PYTHONPATH": libs, **extra}


def token(secret: str) -> str:
    return jwt.encode({"sub": GUEST, "role": "guest", "exp": datetime.now(UTC) + timedelta(hours=4)}, secret, algorithm="HS256")


def stop(name: str) -> None:
    subprocess.run(["pkill", f"-{signal.SIGTERM.value}", "-f", name_pattern(name)], check=False)
    for _ in range(40):
        if subprocess.run(["pgrep", "-f", name_pattern(name)], capture_output=True).returncode != 0:
            return
        time.sleep(0.5)
    subprocess.run(["pkill", "-9", "-f", name_pattern(name)], check=False)


def name_pattern(name: str) -> str:
    return {"agent-parser": "app.agents.run_parser", "property-service": "uvicorn app.main:app --port 8002",
            "ai-watchdog": "app.harness.watchdog", "ai-recorder": "app.recorder.run"}[name]


def start(name: str, folder: str, args: list[str], env: dict[str, str], log: Path, pidfile: Path | None = None) -> int:
    handle = log.open("ab")
    proc = subprocess.Popen([str(PY), *args], cwd=ROOT / folder, env=env, stdout=handle, stderr=handle, start_new_session=True)
    if pidfile is not None:
        pidfile.write_text(str(proc.pid))
    return proc.pid


def wait_http(url: str, seconds: int = 40) -> None:
    for _ in range(seconds * 2):
        try:
            if httpx.get(url, timeout=1).status_code < 500:
                return
        except httpx.HTTPError:
            time.sleep(0.5)
    raise SystemExit(f"{url} did not come up")


def reset_parser_offsets() -> None:
    subprocess.run(["docker", "exec", "rental-kafka", "/opt/kafka/bin/kafka-consumer-groups.sh", "--bootstrap-server",
                    "localhost:9092", "--group", "agent-parser", "--topic", "ai.requests", "--reset-offsets", "--to-latest",
                    "--execute"], check=True, capture_output=True)


def start_watchdog(env: dict[str, str], out: Path, timeout_s: str) -> None:
    stop("ai-watchdog")
    pid = start("ai-watchdog", "services/ai-service", ["-m", "app.harness.watchdog"], child_env(env, TASK_TIMEOUT_S=timeout_s),
                out / "watchdog.log")
    (RUN / "ai-watchdog.pid").write_text(str(pid))


def restart_recorder(env: dict[str, str], out: Path, count: int = 1) -> None:
    stop("ai-recorder")
    time.sleep(1)
    subprocess.run(["docker", "exec", "rental-kafka", "/opt/kafka/bin/kafka-consumer-groups.sh", "--bootstrap-server",
                    "localhost:9092", "--group", "ai-recorder", "--all-topics", "--reset-offsets", "--to-latest", "--execute"],
                   check=True, capture_output=True)
    pids = [start("ai-recorder", "services/ai-service", ["-m", "app.recorder.run"], child_env(env), out / f"recorder-{i}.log")
            for i in range(count)]
    (RUN / "ai-recorder.pid").write_text(str(pids[0]))
    time.sleep(5)


def warm_models(env: dict[str, str]) -> None:
    url = env.get("OLLAMA_URL", "http://127.0.0.1:11434")
    model = env.get("OLLAMA_MODEL", "qwen3:8b")
    httpx.post(f"{url}/api/generate", json={"model": model, "prompt": "ok", "stream": False, "keep_alive": "30m"}, timeout=300)
    httpx.post(f"{url}/api/embed", json={"model": "nomic-embed-text", "input": "ok", "keep_alive": "30m"}, timeout=60)


def apply(cfg: dict, env: dict[str, str], out: Path) -> None:
    start_watchdog(env, out, "900")
    restart_recorder(env, out, cfg.get("recorders", 1))
    warm_models(env)
    stop("agent-parser")
    time.sleep(1)
    reset_parser_offsets()
    stop("property-service")
    shop = child_env(env, REDIS_URL=BENCH_REDIS if cfg["redis"] else "")
    start("property-service", "services/property-service", ["-m", "uvicorn", "app.main:app", "--port", "8002", "--log-level", "warning"],
          shop, out / "property-service.log", RUN / "property-service.pid")
    wait_http("http://127.0.0.1:8002/health")
    parser_env = child_env(env, PARSER_TIMEOUT_S="150", PARSER_DEADLINE_S="200",
                           **({"SEMANTIC_CACHE": "1"} if cfg["semantic"] else {}))
    pids = [start("agent-parser", "services/ai-service", ["-m", "app.agents.run_parser"], parser_env, out / f"parser-{i}.log")
            for i in range(cfg["parsers"])]
    (RUN / "agent-parser.pid").write_text(str(pids[0]))
    time.sleep(6)


def restart_parsers(cfg: dict, env: dict[str, str], out: Path, timeout: str, deadline: str) -> None:
    stop("agent-parser")
    time.sleep(1)
    parser_env = child_env(env, PARSER_TIMEOUT_S=timeout, PARSER_DEADLINE_S=deadline, **({"SEMANTIC_CACHE": "1"} if cfg["semantic"] else {}))
    pids = [start("agent-parser", "services/ai-service", ["-m", "app.agents.run_parser"], parser_env, out / f"parser-fast-{i}.log")
            for i in range(cfg["parsers"])]
    (RUN / "agent-parser.pid").write_text(str(pids[0]))
    time.sleep(6)


def submit(client: httpx.Client, text: str) -> str:
    response = client.post("/ai/requests", json={"request_text": text}, headers={"Idempotency-Key": f"warm-{time.time_ns()}"})
    response.raise_for_status()
    return response.json()["data"]["task_id"]


def warm_up(tok: str) -> int:
    done = 0
    with httpx.Client(base_url="http://127.0.0.1:8007", headers={"Authorization": f"Bearer {tok}"}, timeout=30) as client:
        for text in BASE:
            task = submit(client, text)
            for _ in range(400):
                data = client.get(f"/ai/tasks/{task}").json()["data"]
                if data["agents"]["parser"]["status"] == "COMPLETED":
                    done += 1
                    break
                time.sleep(0.5)
    return done


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[max(0, min(len(ordered) - 1, int(q * len(ordered))))]


def round_trips(jtl: Path, target: Path) -> None:
    with jtl.open() as src, target.open("w", newline="") as dst:
        reader = csv.DictReader(src)
        writer = csv.DictWriter(dst, fieldnames=[f for f in reader.fieldnames if f != "rt_ms"], extrasaction="ignore")
        writer.writeheader()
        for row in reader:
            if row["label"] != COMPLETED or not row.get("rt_ms"):
                continue
            trip = int(row["rt_ms"])
            row["timeStamp"] = str(int(row["timeStamp"]) - trip)
            row["elapsed"] = str(trip)
            writer.writerow(row)


def summarize(trips: Path) -> dict:
    rows = list(csv.DictReader(trips.open()))
    if not rows:
        return {"round_trips": 0, "successes": 0, "failures": 0, "span_s": 0, "success_per_s": 0.0, "all_per_s": 0.0}
    starts = [int(r["timeStamp"]) for r in rows]
    span = (max(s + float(r["elapsed"]) for s, r in zip(starts, rows, strict=True)) - min(starts)) / 1000
    good = [float(r["elapsed"]) for r in rows if r["success"] == "true"]
    result = {"round_trips": len(rows), "successes": len(good), "failures": len(rows) - len(good),
              "span_s": round(span, 1), "success_per_s": round(len(good) / span, 3), "all_per_s": round(len(rows) / span, 3)}
    if good:
        result.update({"avg_ms": round(statistics.mean(good)), "p50_ms": round(percentile(good, .5)),
                       "p95_ms": round(percentile(good, .95)), "p99_ms": round(percentile(good, .99))})
    return result


def mongo_db(env: dict[str, str]):
    from pymongo import MongoClient
    client = MongoClient(env["MONGO_URL"], serverSelectionTimeoutMS=3000, tz_aware=True)
    return client, client[env.get("MONGO_DB", "rental_mongo")]


def clean(env: dict[str, str]) -> None:
    client, db = mongo_db(env)
    tasks = list(db.ai_tasks.find({"guest_id": GUEST}, {"task_id": 1, "trace_id": 1}))
    ids = [t["task_id"] for t in tasks]
    traces = [t["trace_id"] for t in tasks]
    for name in ("ai_tasks", "ai_plans", "debate_messages", "property_pools"):
        db[name].delete_many({"task_id": {"$in": ids}})
    for name in ("step_log", "event_log"):
        if name in db.list_collection_names():
            db[name].delete_many({"trace_id": {"$in": traces}})
    print(f"removed {len(ids)} tasks of {GUEST}")
    client.close()


def restore(env: dict[str, str], out: Path) -> None:
    start_watchdog(env, out, "60")
    restart_recorder(env, out)
    stop("agent-parser")
    time.sleep(1)
    reset_parser_offsets()
    stop("property-service")
    start("property-service", "services/property-service", ["-m", "uvicorn", "app.main:app", "--port", "8002", "--log-level", "warning"],
          child_env(env), out / "property-service.log", RUN / "property-service.pid")
    wait_http("http://127.0.0.1:8002/health")
    pid = start("agent-parser", "services/ai-service", ["-m", "app.agents.run_parser"], child_env(env),
                out / "parser-restored.log")
    (RUN / "agent-parser.pid").write_text(str(pid))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--users", type=int, default=100)
    ap.add_argument("--seconds", type=int, default=300)
    ap.add_argument("--rampup", type=int, default=10)
    ap.add_argument("--only", help="comma separated config ids, for example B,BS")
    ap.add_argument("--clean", action="store_true")
    a = ap.parse_args()
    env = dotenv()
    if a.clean:
        clean(env)
        restore(env, Path(tempfile.gettempdir()))
        return
    out = Path(a.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    tok = token(env["JWT_SECRET"])
    texts = out / "request_texts.txt"
    texts.write_text("\n".join(BASE + REWORDED) + "\n")
    wanted = set(a.only.split(",")) if a.only else None
    jmeter = shutil.which("jmeter") or "jmeter"
    summary = []
    warmed = False
    client, db = mongo_db(env)
    for cid, label, cfg in CONFIGS:
        if wanted and cid not in wanted:
            continue
        print(f"== {cid} {label}", flush=True)
        apply(cfg, env, out)
        if cfg["semantic"] and not warmed:
            db.semantic_cache.delete_many({})
            print(f"   warm-up: {warm_up(tok)} of {len(BASE)} distinct requests parsed", flush=True)
            warmed = True
        if cfg.get("fast_fallback"):
            restart_parsers(cfg, env, out, "8", "20")
        before = db.semantic_cache.count_documents({})
        name = f"{cid}_{label}_{a.users}users"
        jtl, dash = out / f"{name}.jtl", out / name
        for path in (jtl, dash):
            shutil.rmtree(path) if path.is_dir() else path.unlink(missing_ok=True)
        subprocess.run([jmeter, "-n", "-t", str(PLAN), "-l", str(jtl), "-j", str(out / f"{name}-jmeter.log"),
                        f"-Jthreads={a.users}", f"-Jrampup={a.rampup}", f"-Jduration={a.seconds}", f"-Jtoken={tok}",
                        f"-Jtexts={texts}", "-Jsample_variables=rt_ms"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        trips = out / f"{name}-roundtrips.jtl"
        round_trips(jtl, trips)
        row = {"config": cid, "label": label, "users": a.users, "parsers": cfg["parsers"], "semantic_cache": cfg["semantic"],
               "redis_search_cache": cfg["redis"], **summarize(trips),
               "model_calls_in_window": db.semantic_cache.count_documents({}) - before if cfg["semantic"] else None}
        summary.append(row)
        print("  ", row, flush=True)
        subprocess.run([jmeter, "-g", str(trips), "-o", str(dash)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    client.close()
    restore(env, out)
    cols = list(summary[0])
    with (out / "ai_intake_summary.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=cols)
        writer.writeheader()
        writer.writerows(summary)
    (out / "metadata.json").write_text(json.dumps({
        "when": datetime.now(UTC).isoformat(timespec="seconds"), "users": a.users, "seconds": a.seconds, "rampup_s": a.rampup,
        "distinct_requests": len(BASE), "texts_in_rotation": len(BASE) + len(REWORDED), "workload": "POST /ai/requests, poll until parser stage ends",
        "machine": {"platform": platform.platform(), "python": platform.python_version(), "cpus": os.cpu_count()},
        "note": "one laptop runs the load generator, services, Kafka, databases and Ollama; cache warmed once with each distinct request"},
        indent=2))


if __name__ == "__main__":
    main()
