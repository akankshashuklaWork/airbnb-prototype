"""Sample the stack every 5 s during a load run: Kafka lag of the parser and recorder groups, CPU per process,
CPU of the database containers and MongoDB operations per second.

    .venv/bin/python tests/performance/diag_monitor.py ~/perf-results/run/monitor.csv 900

Run it next to ai_intake_compare.py. Needs the stack in Docker (rental-kafka, rental-mongo). Output goes outside the repository.
"""
import csv
import json
import re
import subprocess
import sys
import time

OUT, SECONDS = sys.argv[1], int(sys.argv[2])
KAFKA = "/opt/kafka/bin/kafka-consumer-groups.sh"
ROLES = {
    "parser": "app.agents.run_parser",
    "recorder": "app.recorder.run",
    "ai_api": "create_ai_app",
    "matcher": "app.agents.run_matcher",
    "value": "app.agents.run_value",
    "risk": "app.agents.run_risk",
    "auditor": "app.agents.run_auditor",
    "chair": "app.agents.run_chair",
    "explainer": "app.agents.run_explainer",
    "watchdog": "app.harness.watchdog",
    "property_api": "uvicorn app.main:app --port 8002",
    "ollama": "ollama",
    "jmeter": "ApacheJMeter",
}


def sh(cmd: list[str], timeout: int = 20) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except Exception:
        return ""


def lag(group: str) -> int | None:
    text = sh(["docker", "exec", "rental-kafka", KAFKA, "--bootstrap-server", "localhost:9092", "--describe", "--group", group])
    total, seen = 0, False
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 6 and parts[0] == group and parts[5].isdigit():
            total += int(parts[5])
            seen = True
    return total if seen else None


def cpu_by_role() -> dict[str, float]:
    out = {k: 0.0 for k in ROLES}
    for line in sh(["ps", "-axo", "pcpu,command"]).splitlines()[1:]:
        pcpu, _, cmd = line.strip().partition(" ")
        for role, pat in ROLES.items():
            if pat in cmd:
                try:
                    out[role] += float(pcpu)
                except ValueError:
                    pass
                break
    return out


def mongo_ops() -> dict[str, int]:
    text = sh(["docker", "exec", "rental-mongo", "mongosh", "--quiet", "--eval", "JSON.stringify(db.serverStatus().opcounters)"])
    try:
        raw = json.loads(text.strip().splitlines()[-1])
        return {k: v["low"] for k, v in raw.items() if isinstance(v, dict)}
    except Exception:
        return {}


def docker_cpu() -> dict[str, float]:
    out = {}
    names = ["rental-mongo", "rental-kafka", "rental-mysql", "rental-redis"]
    for line in sh(["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.CPUPerc}}", *names]).splitlines():
        name, _, pct = line.partition(" ")
        try:
            out[name] = float(pct.strip().rstrip("%"))
        except ValueError:
            pass
    return out


def machine_idle() -> float | None:
    m = re.search(r"([\d.]+)% idle", sh(["top", "-l", "1", "-n", "0"]))
    return float(m.group(1)) if m else None


def main() -> None:
    cols = ["t_s", "lag_parser", "lag_recorder", "machine_idle_pct"] + [f"cpu_{r}" for r in ROLES] + \
           ["docker_mongo", "docker_kafka", "docker_mysql", "docker_redis",
            "mongo_insert_s", "mongo_query_s", "mongo_update_s", "mongo_command_s"]
    start, prev, prev_t = time.time(), mongo_ops(), time.time()
    with open(OUT, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        while time.time() - start < SECONDS:
            t0 = time.time()
            cpu, dk, ops = cpu_by_role(), docker_cpu(), mongo_ops()
            dt = max(time.time() - prev_t, 1e-6)
            keys = ("insert", "query", "update", "command")
            rates = [round((ops.get(k, 0) - prev.get(k, 0)) / dt, 1) if ops and prev else "" for k in keys]
            prev, prev_t = ops, time.time()
            w.writerow([round(time.time() - start), lag("agent-parser"), lag("ai-recorder"), machine_idle()] +
                       [round(cpu[r], 1) for r in ROLES] +
                       [dk.get(n, "") for n in ("rental-mongo", "rental-kafka", "rental-mysql", "rental-redis")] + rates)
            fh.flush()
            time.sleep(max(0, 5 - (time.time() - t0)))


if __name__ == "__main__":
    main()
