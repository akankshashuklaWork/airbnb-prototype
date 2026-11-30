from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import mean, median
from typing import Any

from .reflection_compare import POOL_FILE, REQUESTS_FILE, compare, load_run, passes_check, percentile_95

UNREQUESTED = "unrequested_factor_changes_recommendation"


def agent_version(entries: dict[str, dict[str, Any]], agent: str) -> str:
    versions = {(entry.get("opinions") or {}).get(agent, {}).get("agent_version")
                for entry in entries.values() if "error" not in entry}
    if len(versions) != 1 or None in versions:
        raise SystemExit(f"the run does not use one {agent} version throughout: {sorted(versions, key=str)}")
    return versions.pop()


def auditor_findings(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    for row in rows:
        payload = row.get("payload") or {}
        if row.get("event_type") == "debate.round.2.response" and payload.get("agent") == "auditor":
            return list((payload.get("factors_considered") or {}).get("findings") or [])
    return []


def objections(findings_by_request: dict[str, list[dict[str, Any]]], factor: str) -> dict[str, Any]:
    unrequested = {request_id: sorted({finding.get("evidence", {}).get("factor") for finding in findings
                                       if finding.get("rule") == UNREQUESTED})
                   for request_id, findings in findings_by_request.items()}
    return {
        "debates_with_unrequested_factor_objection": sum(1 for factors in unrequested.values() if factors),
        f"debates_where_{factor}_decided_the_leader": sorted(request_id for request_id, factors in unrequested.items()
                                                             if factor in factors),
        "auditor_verdicts": dict(Counter(finding.get("verdict") for findings in findings_by_request.values()
                                         for finding in findings)),
    }


def summarize(run: dict[str, Any], findings: dict[str, list[dict[str, Any]]], agent: str, factor: str,
              constraints: dict[str, dict[str, Any]], pool: dict[str, dict[str, Any]]) -> dict[str, Any]:
    done = [entry for entry in run["entries"].values() if "error" not in entry]
    latencies = [entry["latency_ms"] for entry in done if entry.get("latency_ms") is not None]
    passed = sum(passes_check(entry["final"]["recommended_property_id"], constraints[entry["request_id"]], pool)
                 for entry in done)
    return {
        "agent_version": agent_version(run["entries"], agent),
        "label": run["log"].get("label"),
        "run_started_at": run["log"].get("run_started_at"),
        "requests": len(run["entries"]),
        "errors": len(run["entries"]) - len(done),
        "latency_ms": {"median": median(latencies), "p95": percentile_95(latencies),
                       "mean": round(mean(latencies), 1)} if latencies else None,
        "outcomes": dict(Counter(entry["final"]["outcome"] for entry in done)),
        "approval_check": {"passed": passed, "of": len(done)},
        **objections(findings, factor),
    }


def stored_findings(database, run: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    from .debate_check import task_rows

    found = {}
    for request_id, entry in run["entries"].items():
        if "error" in entry:
            continue
        task = database["ai_tasks"].find_one({"task_id": entry["task_id"]}, {"_id": 0})
        found[request_id] = auditor_findings(task_rows(database, task)) if task else []
    return found


def report(database, before_folder: Path, after_folder: Path, agent: str, factor: str) -> dict[str, Any]:
    pool = {item["property_id"]: item for item in json.loads(POOL_FILE.read_text(encoding="utf-8"))["properties"]}
    constraints = {request["request_id"]: request["constraints"]
                   for request in json.loads(REQUESTS_FILE.read_text(encoding="utf-8"))["requests"]}
    before, after = load_run(before_folder), load_run(after_folder)
    summary_before = summarize(before, stored_findings(database, before), agent, factor, constraints, pool)
    summary_after = summarize(after, stored_findings(database, after), agent, factor, constraints, pool)
    if summary_before["agent_version"] == summary_after["agent_version"]:
        raise SystemExit(f"both runs use {summary_before['agent_version']}; nothing to compare")
    return {"before": summary_before, "after": summary_after, "difference": compare(before, after)}


def main(argv: list[str] | None = None) -> int:
    from pymongo import MongoClient

    from ..config import load_settings

    parser = argparse.ArgumentParser(prog="python -m app.harness.version_compare")
    parser.add_argument("--before", required=True, type=Path)
    parser.add_argument("--after", required=True, type=Path)
    parser.add_argument("--agent", default="value")
    parser.add_argument("--factor", default="amenity_extras")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        result = report(client[settings.mongo_db], args.before, args.after, args.agent, args.factor)
    finally:
        client.close()
    text = json.dumps(result, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
