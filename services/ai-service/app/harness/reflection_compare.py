from __future__ import annotations

import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path
from statistics import mean, median
from typing import Any

from .benchmark_run import CONFIGS, ROOT

POOL_FILE = ROOT / "evaluation" / "data" / "property_pool.json"
REQUESTS_FILE = ROOT / "evaluation" / "data" / "requests.json"
REFLECTING = ("matcher", "risk")


def load_run(folder: Path) -> dict[str, Any]:
    log = json.loads((folder / "run-log.json").read_text(encoding="utf-8"))
    runs = {config: json.loads((folder / f"{config}.json").read_text(encoding="utf-8")) for config in CONFIGS}
    return {"log": log, "entries": {entry["request_id"]: entry for entry in log["entries"]}, "runs": runs}


def reflection_mode(entries: dict[str, dict[str, Any]]) -> str:
    cycles = {(entry.get("opinions") or {}).get(agent, {}).get("reflection", {}).get("cycles")
              for entry in entries.values() for agent in REFLECTING if "error" not in entry}
    if cycles == {1}:
        return "on"
    if cycles == {0}:
        return "off"
    raise SystemExit(f"the run mixes reflection cycles {sorted(cycles, key=str)}; it is neither fully on nor fully off")


def passes_check(property_id: str | None, constraints: dict[str, Any], pool: dict[str, dict[str, Any]]) -> bool:
    if property_id is None:
        return False
    item = pool[property_id]
    return (item["city"] == constraints["city"] and item["max_guests"] >= constraints["guests"]
            and item["nightly_price"] <= constraints["max_price_per_night"]
            and set(constraints.get("required_amenities", [])) <= set(item["amenities"]))


def percentile_95(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def summarize(run: dict[str, Any], constraints: dict[str, dict[str, Any]], pool: dict[str, dict[str, Any]]) -> dict:
    entries = run["entries"]
    done = [entry for entry in entries.values() if "error" not in entry]
    latencies = [entry["latency_ms"] for entry in done if entry.get("latency_ms") is not None]
    actions = {agent: dict(Counter(entry["opinions"][agent]["reflection"]["action"] for entry in done
                                   if agent in entry["opinions"])) for agent in REFLECTING}
    recommended = {entry["request_id"]: entry["final"]["recommended_property_id"] for entry in done}
    passed = sum(passes_check(property_id, constraints[request_id], pool)
                 for request_id, property_id in recommended.items())
    return {
        "mode": reflection_mode(entries),
        "label": run["log"].get("label"),
        "run_started_at": run["log"].get("run_started_at"),
        "requests": len(entries),
        "errors": len(entries) - len(done),
        "latency_ms": {"median": median(latencies), "p95": percentile_95(latencies),
                       "mean": round(mean(latencies), 1), "max": max(latencies)} if latencies else None,
        "reflection_actions": actions,
        "outcomes": dict(Counter(entry["final"]["outcome"] for entry in done)),
        "approval_check": {"passed": passed, "of": len(done),
                           "rate": round(passed / len(done), 4) if done else None},
    }


def compare(on: dict[str, Any], off: dict[str, Any]) -> dict[str, Any]:
    on_rec = {request_id: entry["final"]["recommended_property_id"]
              for request_id, entry in on["entries"].items() if "error" not in entry}
    off_rec = {request_id: entry["final"]["recommended_property_id"]
               for request_id, entry in off["entries"].items() if "error" not in entry}
    shared = sorted(set(on_rec) & set(off_rec))
    differing = {}
    for config in CONFIGS:
        on_rankings, off_rankings = on["runs"][config]["rankings"], off["runs"][config]["rankings"]
        differing[config] = sorted(request_id for request_id in shared
                                   if on_rankings.get(request_id) != off_rankings.get(request_id))
    return {
        "requests_compared": len(shared),
        "recommendation_changed": sorted(request_id for request_id in shared
                                         if on_rec[request_id] != off_rec[request_id]),
        "ranking_changed": differing,
    }


def report(on_folder: Path, off_folder: Path) -> dict[str, Any]:
    pool = {item["property_id"]: item for item in json.loads(POOL_FILE.read_text(encoding="utf-8"))["properties"]}
    constraints = {request["request_id"]: request["constraints"]
                   for request in json.loads(REQUESTS_FILE.read_text(encoding="utf-8"))["requests"]}
    on, off = load_run(on_folder), load_run(off_folder)
    summary_on, summary_off = summarize(on, constraints, pool), summarize(off, constraints, pool)
    if (summary_on["mode"], summary_off["mode"]) != ("on", "off"):
        raise SystemExit(f"--on is a reflection-{summary_on['mode']} run and --off a reflection-{summary_off['mode']} run")
    return {"reflection_on": summary_on, "reflection_off": summary_off, "difference": compare(on, off)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.harness.reflection_compare")
    parser.add_argument("--on", required=True, type=Path)
    parser.add_argument("--off", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    text = json.dumps(report(args.on, args.off), indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
