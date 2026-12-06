from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from .debate_check import Api, city_name, create_listings, seed_features

SCENARIOS = (
    ("baseline", None, None),
    ("invalid_matcher", "invalid:matcher", "matcher"),
    ("delayed_risk", "delay:risk:30", "risk"),
)
EXPECTED_STEP = {"invalid": "INVALID_OUTPUT", "delay": "LATE_DROPPED"}
LIMIT_SECONDS = 60.0


def _instant(value: Any) -> datetime | None:
    if isinstance(value, datetime):
        return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, str) and value:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.astimezone(UTC) if parsed.tzinfo else parsed.replace(tzinfo=UTC)
    return None


def latency_seconds(task: dict[str, Any]) -> float | None:
    created = _instant(task.get("created_datetime"))
    decided = next(
        (_instant(entry.get("at")) for entry in task.get("state_history", []) if entry.get("state") == "AWAITING_APPROVAL"),
        None,
    )
    if created is None or decided is None:
        return None
    return round((decided - created).total_seconds(), 3)


def step_lines(log_dir: Path, agent: str, trace_id: str) -> list[dict[str, Any]]:
    path = log_dir / f"agent-{agent}.log"
    if not path.exists():
        return []
    lines = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if trace_id not in line:
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if record.get("trace_id") == trace_id:
            lines.append(record)
    return lines


def wait_for_log(log_dir: Path, fault: str, agent: str, trace_id: str) -> list[dict[str, Any]]:
    parts = fault.split(":")
    expected = EXPECTED_STEP[parts[0]]
    delay = float(parts[2]) if parts[0] == "delay" and len(parts) == 3 else 0.0
    deadline = time.monotonic() + delay + 15.0
    while True:
        lines = step_lines(log_dir, agent, trace_id)
        if any(record.get("status") == expected for record in lines) or time.monotonic() >= deadline:
            return lines
        time.sleep(0.5)


def evaluate(
    name: str,
    fault: str | None,
    agent: str | None,
    task: dict[str, Any],
    final: dict[str, Any] | None,
    rows: list[dict[str, Any]],
    steps: list[dict[str, Any]],
    baseline: dict[str, Any] | None,
) -> dict[str, Any]:
    latency = latency_seconds(task)
    report: dict[str, Any] = {
        "scenario": name,
        "inject_fault": fault,
        "task_id": task.get("task_id"),
        "trace_id": task.get("trace_id"),
        "state": task.get("state"),
        "latency_seconds": latency,
        "outcome": (final or {}).get("outcome"),
        "recommended_property_id": (final or {}).get("recommended_property_id"),
        "confidence": (final or {}).get("confidence"),
        "missing_agents": (final or {}).get("missing_agents"),
        "limitations": (final or {}).get("limitations"),
        "harness_log": [
            {key: record.get(key) for key in ("event_type", "status", "error")}
            for record in steps
        ],
        "checks": {},
    }
    checks = report["checks"]
    checks["finished_awaiting_approval"] = task.get("state") == "AWAITING_APPROVAL" and final is not None
    checks["within_60_seconds"] = latency is not None and latency <= LIMIT_SECONDS
    if agent is None:
        checks["no_missing_agents"] = final is not None and final.get("missing_agents") == []
    else:
        kind = fault.split(":")[0]
        checks["missing_only_the_faulty_agent"] = final is not None and final.get("missing_agents") == [agent]
        checks["outcome_partial"] = final is not None and final.get("outcome") in {"PARTIAL", "DEADLOCK_FORCED"}
        checks["limitation_names_the_agent"] = final is not None and (
            f"The recommendation is partial because these agents were missing: {agent}." in final.get("limitations", [])
        )
        checks["harness_logged_the_fault"] = any(
            record.get("status") == EXPECTED_STEP[kind] and record.get("event_type") == "debate.round.0.opinion"
            for record in steps
        )
        checks["faulty_opinion_never_stored"] = not any(
            row.get("event_type") == "debate.round.0.opinion" and row.get("producer") == f"agent-{agent}"
            for row in rows
        )
    if baseline is not None and final is not None:
        report["compared_with_baseline"] = {
            "extra_latency_seconds": (
                round(latency - baseline["latency_seconds"], 3)
                if latency is not None and baseline["latency_seconds"] is not None else None
            ),
            "same_recommendation": final.get("recommended_property_id") == baseline["recommended_property_id"],
            "confidence_change": (
                round(final["confidence"] - baseline["confidence"], 6)
                if baseline["confidence"] is not None else None
            ),
        }
    report["passed"] = all(checks.values())
    return report


def wait_for_decision(api: Api, token: str, task_id: str, timeout: float) -> str:
    deadline = time.monotonic() + timeout
    state = ""
    while time.monotonic() < deadline:
        state = api.get(f"{api.ai_url}/ai/tasks/{task_id}", token)["state"]
        if state in {"AWAITING_APPROVAL", "COMPLETED", "FAILED", "TIMED_OUT"}:
            return state
        time.sleep(0.25)
    return state


def run(database, args: argparse.Namespace) -> dict[str, Any]:
    import httpx

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    check_in = date.today() + timedelta(days=args.days_ahead)
    check_out = check_in + timedelta(days=3)
    reports: list[dict[str, Any]] = []
    with httpx.Client(timeout=15.0) as client:
        api = Api(client, args.user_url, args.property_url, args.ai_url)
        host = api.person("host", {"name": f"US-39 Host {run_id}"}, run_id)
        guest = api.person("guest", {"first_name": "Fault", "last_name": f"Check{run_id[-6:]}"}, run_id)
        city = city_name(0)
        listings = create_listings(api, host, city)
        seed_features(database, listings, host["id"])
        text = (
            f"Looking for a place in {city} for 2 guests from {check_in.isoformat()} to "
            f"{check_out.isoformat()} under $170 per night with wifi"
        )
        baseline = None
        for name, fault, agent in SCENARIOS:
            body: dict[str, Any] = {"request_text": text}
            if fault is not None:
                body["inject_fault"] = fault
            submitted = api.post(
                f"{api.ai_url}/ai/requests", body, token=guest["token"], key=f"us39-{uuid.uuid4()}", expect=202
            )
            wait_for_decision(api, guest["token"], submitted["task_id"], args.timeout)
            time.sleep(1.0)
            task = database["ai_tasks"].find_one({"task_id": submitted["task_id"]}, {"_id": 0})
            rows = list(database["debate_messages"].find({"task_id": submitted["task_id"]}, {"_id": 0}))
            final = next((row["payload"] for row in rows if row.get("event_type") == "ai.results.final"), None)
            steps = wait_for_log(Path(args.log_dir), fault, agent, task["trace_id"]) if agent else []
            report = evaluate(name, fault, agent, task, final, rows, steps, baseline)
            if fault is None:
                baseline = report
            reports.append(report)
    return {
        "run_id": run_id,
        "request_text_city_is_generated": True,
        "summary": {
            "scenarios": len(reports),
            "passed": sum(1 for report in reports if report["passed"]),
        },
        "scenarios": reports,
    }


def main(argv: list[str] | None = None) -> int:
    from pymongo import MongoClient

    from ..config import load_settings

    parser = argparse.ArgumentParser(prog="python -m app.harness.fault_check")
    parser.add_argument("--log-dir", default=str(Path(__file__).resolve().parents[4] / ".run"))
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--days-ahead", type=int, default=180)
    parser.add_argument("--user-url", default="http://127.0.0.1:8001")
    parser.add_argument("--property-url", default="http://127.0.0.1:8002")
    parser.add_argument("--ai-url", default="http://127.0.0.1:8007")
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        result = run(client[settings.mongo_db], args)
    finally:
        client.close()
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))
    shown = ("scenario", "passed", "latency_seconds", "outcome", "missing_agents")
    for report in result["scenarios"]:
        print(json.dumps({key: report[key] for key in shown}))
    return 0 if result["summary"]["passed"] == result["summary"]["scenarios"] else 1


if __name__ == "__main__":
    sys.exit(main())
