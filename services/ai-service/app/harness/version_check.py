from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from ..agents import matcher, value
from .debate_check import Api, city_name, seed_features, wait_for_states


@dataclass(frozen=True)
class Listing:
    label: str
    price: int
    amenities: tuple[str, ...]
    rating: float | None = None
    review_count: int | None = None


@dataclass(frozen=True)
class Plan:
    default_version: str
    fixed_weights: dict[str, float]
    candidate_weights: dict[str, float]
    listings: tuple[Listing, ...]
    flips_top_choice: bool = True


PLANS = {
    "matcher": Plan(
        matcher.DEFAULT_VERSION,
        matcher.WEIGHTS,
        {"price_fit": 0.8, "amenity_fit": 0.1, "rating_fit": 0.1},
        (Listing("cheap", 80, ("wifi", "kitchen")), Listing("roomy", 160, ("wifi", "kitchen", "pool", "gym"))),
        flips_top_choice=False,
    ),
    "value": Plan(
        value.DEFAULT_VERSION,
        value.WEIGHTS,
        {"rating_price_ratio": 0.1, "amenity_extras": 0.8, "review_confidence": 0.1},
        (Listing("cheap", 80, ("wifi", "kitchen"), 4.8, 40),
         Listing("roomy", 160, ("wifi", "kitchen", "pool", "gym"), 4.2, 3)),
    ),
}
SAME_TOP_CHOICE = ("Every candidate in the pool meets the budget and every required amenity (#165), "
                   "so a matcher weight change moves its scores but cannot reorder them.")
NOT_MEASURED = {"status": "NOT_MEASURED", "reason": "Version switch check only; no benchmark labels exist yet."}
RUNS = ("before", "after_promote", "after_rollback")


def registry(database, agent: str) -> list[dict[str, Any]]:
    rows = database["agent_versions"].find({"agent": agent}, {"_id": 0, "version_id": 1, "status": 1, "weights": 1})
    return sorted(rows, key=lambda row: row["version_id"])


def agent_opinion(database, task_id: str, agent: str) -> dict[str, Any] | None:
    row = database["debate_messages"].find_one(
        {"task_id": task_id, "event_type": "debate.round.0.opinion", "payload.agent": agent}, {"_id": 0}
    )
    return row["payload"] if row else None


def final_result(database, task_id: str) -> dict[str, Any] | None:
    row = database["debate_messages"].find_one({"task_id": task_id, "event_type": "ai.results.final"}, {"_id": 0})
    return row["payload"] if row else None


def wait_for_opinion(database, task_id: str, agent: str, timeout: float) -> dict[str, Any] | None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        opinion = agent_opinion(database, task_id, agent)
        if opinion is not None:
            return opinion
        time.sleep(0.25)
    return None


def reviewer(client, url: str, token: str) -> dict[str, Any]:
    response = client.post(url, headers={"X-Reviewer-Token": token})
    if response.status_code != 200:
        raise RuntimeError(f"{url} answered {response.status_code}: {response.text[:300]}")
    return response.json()["data"]["version"]


def set_test_ratings(listings: dict[str, Listing]) -> None:
    import pymysql

    connection = pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"), port=int(os.getenv("MYSQL_PORT", "3307")), user="property_svc",
        password=os.getenv("PROPERTY_DB_PASSWORD", "dev_property_pw"), database="property_db", connect_timeout=3,
    )
    try:
        with connection.cursor() as cursor:
            for property_id, listing in listings.items():
                changed = cursor.execute(
                    "UPDATE properties SET rating = %s, review_count = %s WHERE property_id = %s AND title LIKE %s",
                    (listing.rating, listing.review_count, property_id, "B1 %"),
                )
                if changed != 1:
                    raise RuntimeError(f"could not set the test rating on {property_id}")
        connection.commit()
    finally:
        connection.close()


def run_debate(api: Api, database, guest: dict[str, Any], text: str, names: dict[str, str], agent: str,
               timeout: float) -> dict[str, Any]:
    submitted = api.post(f"{api.ai_url}/ai/requests", {"request_text": text}, token=guest["token"],
                         key=f"b1-{uuid.uuid4()}", expect=202)
    task_id = submitted["task_id"]
    [state] = wait_for_states(api, [guest], [task_id], timeout)
    opinion = wait_for_opinion(database, task_id, agent, 5.0)
    task = database["ai_tasks"].find_one({"task_id": task_id}, {"_id": 0, "trace_id": 1})
    final = final_result(database, task_id)
    result = {"task_id": task_id, "trace_id": task["trace_id"] if task else None, "state": state}
    if opinion is None:
        return {**result, "agent_version": None, "top1": None, "ranking": [], "final_recommendation": None}
    return {
        **result,
        "agent_version": opinion["agent_version"],
        "top1": names.get(opinion["top1"], opinion["top1"]),
        "ranking": [
            {"listing": names.get(item["property_id"], item["property_id"]), "score": item["score"],
             "factors": item["factors"]}
            for item in opinion["ranking"]
        ],
        "final_recommendation": names.get(final["recommended_property_id"]) if final else None,
    }


def run_command(database, args: argparse.Namespace) -> dict[str, Any]:
    import httpx

    agent = args.agent
    plan = PLANS[agent]
    active = database["agent_versions"].find_one({"agent": agent, "status": "ACTIVE"}, {"_id": 0})
    if not active or active.get("version_id") != plan.default_version or active.get("weights") != plan.fixed_weights:
        raise RuntimeError(
            f"the active {agent} version must be {plan.default_version} with the fixed weights; found {active}"
        )
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    candidate_id = f"{agent}-v2-check-{run_id}".lower()
    check_in = date.today() + timedelta(days=args.days_ahead)
    check_out = check_in + timedelta(days=3)
    city = city_name(0)
    text = (f"Looking for a place in {city} for 2 guests from {check_in.isoformat()} to "
            f"{check_out.isoformat()} with wifi and kitchen")
    report: dict[str, Any] = {
        "run_id": run_id,
        "agent": agent,
        "request_text": text,
        "candidate_version": candidate_id,
        "fixed_weights": plan.fixed_weights,
        "candidate_weights": plan.candidate_weights,
        "registry_at_start": registry(database, agent),
    }
    with httpx.Client(timeout=15.0) as client:
        api = Api(client, args.user_url, args.property_url, args.ai_url)
        host = api.person("host", {"name": f"B1 Host {run_id}"}, run_id)
        guest = api.person("guest", {"first_name": "Version", "last_name": f"Check{run_id[-6:]}"}, run_id)
        created: dict[str, Listing] = {}
        for listing in plan.listings:
            answer = api.post(f"{api.property_url}/properties/create", {
                "title": f"B1 {listing.label} listing in {city}",
                "description": "Listing created for the agent version check.",
                "property_type": "APARTMENT",
                "address_line": f"{listing.price} Version Street",
                "city": city,
                "state": "CA",
                "capacity": 4,
                "bedrooms": 1,
                "bathrooms": 1,
                "nightly_price": listing.price,
                "cleaning_fee": 20,
                "amenities": list(listing.amenities),
            }, token=host["token"], expect=201)
            created[answer["property_id"]] = listing
        rated = {property_id: listing for property_id, listing in created.items() if listing.rating is not None}
        if rated:
            set_test_ratings(rated)
        names = {property_id: listing.label for property_id, listing in created.items()}
        seed_features(database, list(names), host["id"])
        report["listings"] = {
            listing.label: {
                "property_id": property_id,
                "nightly_price": listing.price,
                "amenities": list(listing.amenities),
                "rating": listing.rating if listing.rating is not None else 0.0,
                "review_count": listing.review_count if listing.review_count is not None else 0,
                "rating_source": "set directly in MySQL by this check" if listing.rating is not None
                else "new listing, no reviews",
            }
            for property_id, listing in created.items()
        }
        report["before"] = run_debate(api, database, guest, text, names, agent, args.timeout)
        database["agent_versions"].insert_one({
            "version_id": candidate_id,
            "agent": agent,
            "status": "CANDIDATE",
            "weights": plan.candidate_weights,
            "created_datetime": datetime.now(UTC),
            "evaluation": {name: NOT_MEASURED for name in ("candidate", "previous", "baseline")},
        })
        try:
            promoted = reviewer(client, f"{args.ai_url}/ai/versions/{candidate_id}/promote", args.reviewer_token)
            report["promote_answer"] = {key: promoted.get(key) for key in ("version_id", "status", "previous_version_id")}
            report["registry_after_promote"] = registry(database, agent)
            report["after_promote"] = run_debate(api, database, guest, text, names, agent, args.timeout)
            restored = reviewer(client, f"{args.ai_url}/ai/versions/{candidate_id}/rollback", args.reviewer_token)
        finally:
            if database["agent_versions"].find_one({"version_id": candidate_id, "status": "ACTIVE"}):
                reviewer(client, f"{args.ai_url}/ai/versions/{candidate_id}/rollback", args.reviewer_token)
        report["rollback_answer"] = {key: restored.get(key) for key in ("version_id", "status")}
        report["registry_after_rollback"] = registry(database, agent)
        report["after_rollback"] = run_debate(api, database, guest, text, names, agent, args.timeout)
    before, promoted_run, restored_run = (report[name] for name in RUNS)
    report["checks"] = {
        "before_used_fixed_version": before["agent_version"] == plan.default_version,
        "promote_switched_the_recorded_version": promoted_run["agent_version"] == candidate_id,
        "promote_changed_the_scores": bool(promoted_run["ranking"]) and promoted_run["ranking"] != before["ranking"],
        "both_listings_ranked": all(len(run["ranking"]) == len(plan.listings)
                                    for run in (before, promoted_run, restored_run)),
        "rollback_restored_the_recorded_version": restored_run["agent_version"] == plan.default_version,
        "rollback_restored_the_same_ranking": bool(before["ranking"]) and restored_run["ranking"] == before["ranking"],
        "every_debate_finished": all(run["state"] in ("AWAITING_APPROVAL", "COMPLETED")
                                     for run in (before, promoted_run, restored_run)),
    }
    if plan.flips_top_choice:
        report["checks"]["promote_changed_the_top_choice"] = (
            promoted_run["top1"] is not None and promoted_run["top1"] != before["top1"])
    else:
        report["checks"]["promote_kept_the_top_choice"] = promoted_run["top1"] == before["top1"]
        report["top_choice_note"] = SAME_TOP_CHOICE
    report["passed"] = all(report["checks"].values())
    return report


def main(argv: list[str] | None = None) -> int:
    from pymongo import MongoClient

    from ..config import load_settings

    parser = argparse.ArgumentParser(prog="python -m app.harness.version_check")
    parser.add_argument("--agent", choices=sorted(PLANS), default="matcher")
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--days-ahead", type=int, default=150)
    parser.add_argument("--user-url", default="http://127.0.0.1:8001")
    parser.add_argument("--property-url", default="http://127.0.0.1:8002")
    parser.add_argument("--ai-url", default="http://127.0.0.1:8007")
    parser.add_argument("--output")
    args = parser.parse_args(argv)
    args.reviewer_token = os.getenv("AI_REVIEWER_TOKEN", "")
    if not args.reviewer_token:
        print("Set AI_REVIEWER_TOKEN to the reviewer token the AI service was started with.", file=sys.stderr)
        return 2
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        result = run_command(client[settings.mongo_db], args)
    finally:
        client.close()
    text = json.dumps(result, indent=2, default=str)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    summary = {key: result[key] for key in ("agent", "candidate_version", "checks", "passed")}
    summary["top1"] = {name: result[name]["top1"] for name in RUNS}
    summary["agent_version"] = {name: result[name]["agent_version"] for name in RUNS}
    print(json.dumps(summary, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
