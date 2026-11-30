from __future__ import annotations

import argparse
import json
import sys
from copy import deepcopy
from math import isclose
from pathlib import Path
from typing import Any

from ..agents.chair_decision import consolidated_ranking
from ..domain.why_not import rescore, why_not

TOLERANCE = 0.00001


def runner_up(final: dict[str, Any], rows: list[dict[str, Any]]) -> str | None:
    recommended = final.get("recommended_property_id")
    if recommended is None:
        return None
    if final.get("runner_up_property_id"):
        return final["runner_up_property_id"]
    opinions = {
        row["payload"]["agent"]: row["payload"]
        for row in rows
        if row.get("event_type") == "debate.round.0.opinion"
    }
    ranking = consolidated_ranking(opinions) if opinions else []
    return next((row["property_id"] for row in ranking if row["property_id"] != recommended), None)


def independent_rank(
    pool: dict[str, Any],
    features: dict[str, dict[str, Any]],
    agents: set[str],
    property_id: str,
    change: dict[str, Any],
) -> int | None:
    pool, features = deepcopy(pool), deepcopy(features)
    item = next(row for row in pool["properties"] if row["property_id"] == property_id)
    if change["change"] == "nightly_price":
        item["nightly_price"] = change["to"]
    elif change["change"] == "amenities":
        item["amenities"] = sorted(set(item.get("amenities") or []) | set(change["add"]))
    else:
        features[property_id] = {**features[property_id], **change["to"]}
    opinions = {name: value for name, value in rescore(pool, features, agents).items() if value is not None}
    ranking = consolidated_ranking(opinions) if opinions else []
    return next((index + 1 for index, row in enumerate(ranking) if row["property_id"] == property_id), None)


def verify(
    task: dict[str, Any],
    pool: dict[str, Any],
    rows: list[dict[str, Any]],
    features: dict[str, dict[str, Any]],
    property_id: str,
) -> dict[str, Any]:
    result = why_not(task, pool, rows, features, property_id)
    report: dict[str, Any] = {
        "task_id": task["task_id"],
        "property_id": property_id,
        "status": result["status"],
        "explanation_text": result["explanation_text"],
        "deltas_match": None,
        "recomputed_matches_stored": (result["recomputed"] or {}).get("matches_stored"),
        "flips": [],
        "problems": [],
    }
    if result["status"] not in {"OUTSCORED", "DECIDED_BY_RULE"}:
        return report
    stored = {
        row["payload"]["agent"]: {item["property_id"]: item for item in row["payload"]["ranking"]}
        for row in rows
        if row.get("event_type") == "debate.round.0.opinion"
    }
    winner = result["recommended_property_id"]
    deltas_ok = True
    for row in result["agent_scores"]:
        ranking = stored[row["agent"]]
        own = ranking.get(property_id, {}).get("score", 0.0)
        other = ranking.get(winner, {}).get("score", 0.0)
        factor_sum = sum(item["delta"] for item in result["factor_deltas"] if item["agent"] == row["agent"])
        if not isclose(row["delta"], own - other, abs_tol=TOLERANCE):
            deltas_ok = False
            report["problems"].append(f"{row['agent']} score delta does not equal the stored scores")
        if not isclose(factor_sum, row["delta"], abs_tol=TOLERANCE):
            deltas_ok = False
            report["problems"].append(f"{row['agent']} factor deltas do not add up to its score delta")
    total = sum(item["consolidated_delta"] for item in result["factor_deltas"])
    if not isclose(total, -result["scores"]["gap"], abs_tol=TOLERANCE):
        deltas_ok = False
        report["problems"].append("consolidated factor deltas do not add up to the score gap")
    report["deltas_match"] = deltas_ok
    if result["recomputed"] is None or not result["recomputed"]["matches_stored"]:
        report["problems"].append("recomputed scores differ from the stored opinions")
    agents = set(stored)
    for change in result["flipping_changes"]:
        rank = independent_rank(pool, features, agents, property_id, change)
        entry = {
            key: change[key]
            for key in ("change", "factor", "needed_change", "from", "to", "add", "signal")
            if key in change
        }
        entry["rank_after_change"] = rank
        entry["confirmed"] = rank == 1
        if change["change"] == "nightly_price":
            previous = dict(change, to=round(change["to"] + change["step"], 2))
            entry["rank_one_step_less"] = (
                independent_rank(pool, features, agents, property_id, previous)
                if previous["to"] < change["from"] else None
            )
            entry["smallest_step"] = entry["rank_one_step_less"] != 1
            if not entry["smallest_step"]:
                report["problems"].append("a smaller price cut also flips the ranking")
        if not entry["confirmed"]:
            report["problems"].append(f"{change['change']} change did not flip the ranking when applied")
        report["flips"].append(entry)
    return report


def check(database, limit: int) -> dict[str, Any]:
    cursor = database["ai_tasks"].find(
        {"result_message_id": {"$ne": None}}, {"_id": 0}
    ).sort("created_datetime", -1)
    reports = []
    skipped = 0
    for task in cursor:
        if len(reports) >= limit:
            break
        rows = list(database["debate_messages"].find({"task_id": task["task_id"]}, {"_id": 0}).sort("seq", 1))
        finals = [row["payload"] for row in rows if row.get("event_type") == "ai.results.final"]
        pool = database["property_pools"].find_one({"pool_id": task.get("pool_id")}, {"_id": 0})
        candidate = runner_up(finals[-1], rows) if finals else None
        if pool is None or candidate is None:
            skipped += 1
            continue
        ids = [item["property_id"] for item in pool["properties"]]
        features = {
            row["property_id"]: row
            for row in database["property_features"].find({"property_id": {"$in": ids}}, {"_id": 0})
        }
        reports.append(verify(task, pool, rows, features, candidate))
    flips = [flip for report in reports for flip in report["flips"]]
    summary = {
        "runner_ups_checked": len(reports),
        "tasks_skipped_without_runner_up": skipped,
        "deltas_match": sum(1 for report in reports if report["deltas_match"]),
        "recomputed_matches_stored": sum(1 for report in reports if report["recomputed_matches_stored"]),
        "runner_ups_with_a_flip": sum(1 for report in reports if report["flips"]),
        "flips_found": len(flips),
        "flips_confirmed": sum(1 for flip in flips if flip["confirmed"]),
        "problems": sum(len(report["problems"]) for report in reports),
    }
    return {"summary": summary, "reports": reports}


def main(argv: list[str] | None = None) -> int:
    from pymongo import MongoClient

    from ..config import load_settings

    parser = argparse.ArgumentParser(prog="python -m app.harness.why_not_check")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        result = check(client[settings.mongo_db], args.limit)
    finally:
        client.close()
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(json.dumps(result, indent=2, default=str) + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))
    summary = result["summary"]
    ok = (
        summary["runner_ups_checked"] >= args.limit
        and summary["problems"] == 0
        and summary["deltas_match"] == summary["runner_ups_checked"]
        and summary["flips_confirmed"] == summary["flips_found"]
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
