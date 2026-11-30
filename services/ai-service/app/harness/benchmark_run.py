from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from ..agents.chair_decision import consolidated_ranking
from ..domain.debate_audit import ReplayError, replay_decision
from .case_check import without_auditor
from .debate_check import FINAL_STATES, Api, task_rows

ROOT = Path(__file__).resolve().parents[4]
REQUESTS_FILE = ROOT / "evaluation" / "data" / "requests.json"
RAW_RUNS = ROOT / "evaluation" / "raw-runs"
ADJUDICATION = ROOT / "evaluation" / "labels" / "adjudication.json"
STAY = " The stay is from 2027-03-10 to 2027-03-13."
CONFIGS = ("filter_count_baseline", "single_agent_matching", "full_debate_without_auditor", "full_debate_with_auditor")


def filters_met(item: dict[str, Any], requirements: dict[str, Any]) -> int:
    count = 0
    budget = requirements.get("max_price_per_night")
    if budget is not None and item["nightly_price"] <= budget:
        count += 1
    amenities = set(item.get("amenities") or [])
    count += sum(1 for amenity in requirements.get("required_amenities") or [] if amenity in amenities)
    min_rating = requirements.get("min_rating")
    if min_rating is not None and item["rating"] >= min_rating:
        count += 1
    return count


def baseline_ranking(pool: dict[str, Any]) -> list[str]:
    requirements = pool["requirements"]
    ordered = sorted(pool["properties"], key=lambda item: -filters_met(item, requirements))
    return [item["property_id"] for item in ordered]


def stored(rows: list[dict[str, Any]], message_id: str) -> dict[str, Any]:
    row = next((row for row in rows if row.get("idempotency_key") == message_id), None)
    if row is None:
        raise ReplayError(f"stored message {message_id} was not found")
    return row["payload"]


def debate_order(decision: dict[str, Any], opinions: dict[str, dict[str, Any]]) -> list[str]:
    head = [decision.get("recommended_property_id"), decision.get("runner_up_property_id")]
    order = [property_id for property_id in head if property_id]
    for row in consolidated_ranking(opinions):
        if row["property_id"] not in order:
            order.append(row["property_id"])
    return order


def rankings(pool: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    final = next(row["payload"] for row in rows if row.get("event_type") == "ai.results.final")
    inputs = final["decision_inputs"]
    opinions = {agent: stored(rows, ref) for agent, ref in inputs["opinion_message_ids"].items()}
    with_auditor = replay_decision(pool, rows)
    no_auditor = replay_decision(pool, without_auditor(rows))
    matcher = opinions.get("matcher")
    return {
        "rankings": {
            "filter_count_baseline": baseline_ranking(pool),
            "single_agent_matching": [row["property_id"] for row in matcher["ranking"]] if matcher else [],
            "full_debate_without_auditor": debate_order(no_auditor, opinions),
            "full_debate_with_auditor": debate_order(final, opinions),
        },
        "replay_matches_stored": with_auditor["recommended_property_id"] == final["recommended_property_id"],
        "auditor_changed_recommendation":
            with_auditor["recommended_property_id"] != no_auditor["recommended_property_id"],
        "final": {name: final.get(name) for name in ("outcome", "recommended_property_id", "runner_up_property_id",
                                                     "missing_agents", "decision_rule_applied", "confidence")},
        "opinions": {agent: {"agent_version": opinion.get("agent_version"),
                             "reflection": {key: (opinion.get("reflection") or {}).get(key)
                                            for key in ("cycles", "action", "reason")}}
                     for agent, opinion in sorted(opinions.items())},
    }


def latency_ms(task: dict[str, Any]) -> float | None:
    history = task.get("state_history") or []
    start = next((entry["at"] for entry in history if entry["state"] == "WAITING"), None)
    end = next((entry["at"] for entry in history if entry["state"] == "AWAITING_APPROVAL"), None)
    if not start or not end:
        return None
    parse = lambda value: datetime.fromisoformat(value.replace("Z", "+00:00"))  # noqa: E731
    return round((parse(end) - parse(start)).total_seconds() * 1000, 1)


def run_one(api: Api, database, guest: dict[str, Any], request: dict[str, Any], timeout: float) -> dict[str, Any]:
    text = request["prompt"] + STAY
    task_id = api.post(f"{api.ai_url}/ai/requests", {"request_text": text}, token=guest["token"],
                       key=f"b3-{uuid.uuid4()}", expect=202)["task_id"]
    deadline, state = time.monotonic() + timeout, ""
    while time.monotonic() < deadline:
        state = api.get(f"{api.ai_url}/ai/tasks/{task_id}", guest["token"])["state"]
        if state in FINAL_STATES:
            break
        time.sleep(0.25)
    task = database["ai_tasks"].find_one({"task_id": task_id}, {"_id": 0})
    entry = {"request_id": request["request_id"], "request_text": text, "task_id": task_id,
             "trace_id": task["trace_id"], "state": state, "latency_ms": latency_ms(task)}
    pool = database["property_pools"].find_one({"pool_id": task.get("pool_id")}, {"_id": 0})
    if state != "AWAITING_APPROVAL" or pool is None:
        return entry | {"error": f"debate ended in state {state!r}"}
    entry |= {"parser": pool.get("parser"), "pool_size": len(pool["properties"])}
    try:
        return entry | rankings(pool, task_rows(database, task))
    except (ReplayError, KeyError, StopIteration) as exc:
        return entry | {"error": f"rankings could not be built: {exc}"}


def check_output(output: Path) -> None:
    if output.resolve() == RAW_RUNS.resolve() and not ADJUDICATION.exists():
        raise SystemExit("evaluation/raw-runs is for the final runs: commit both label files and "
                         "evaluation/labels/adjudication.json first")


def write_runs(output: Path, dataset_id: str, started: str, entries: list[dict[str, Any]], label: str) -> None:
    output.mkdir(parents=True, exist_ok=True)
    for config in CONFIGS:
        run = {"dataset_id": dataset_id, "config": config, "run_started_at": started,
               "rankings": {entry["request_id"]: entry["rankings"][config] for entry in entries if "rankings" in entry}}
        (output / f"{config}.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    log = {"dataset_id": dataset_id, "run_started_at": started, "label": label, "stay_added": STAY.strip(),
           "requests": len(entries), "errors": sum(1 for entry in entries if "error" in entry), "entries": entries}
    (output / "run-log.json").write_text(json.dumps(log, indent=2, default=str) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    import httpx
    from pymongo import MongoClient

    from ..config import load_settings

    parser = argparse.ArgumentParser(prog="python -m app.harness.benchmark_run")
    parser.add_argument("--output", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--user-url", default="http://127.0.0.1:8001")
    parser.add_argument("--ai-url", default="http://127.0.0.1:8007")
    args = parser.parse_args(argv)
    output = Path(args.output)
    check_output(output)
    request_set = json.loads(REQUESTS_FILE.read_text(encoding="utf-8"))
    requests = request_set["requests"][:args.limit] if args.limit else request_set["requests"]
    started = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    entries = []
    try:
        with httpx.Client(timeout=15.0) as http:
            api = Api(http, args.user_url, "", args.ai_url)
            guest = api.person("guest", {"first_name": "Benchmark", "last_name": f"Run{started[-9:-1]}"},
                               started.replace(":", ""))
            for request in requests:
                entry = run_one(api, client[settings.mongo_db], guest, request, args.timeout)
                entries.append(entry)
                print(json.dumps({key: entry.get(key) for key in ("request_id", "state", "latency_ms", "error")}),
                      flush=True)
    finally:
        client.close()
    write_runs(output, request_set["dataset_id"], started, entries, args.label)
    errors = sum(1 for entry in entries if "error" in entry)
    print(json.dumps({"output": str(output), "requests": len(entries), "errors": errors}))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
