from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from ..domain.debate_audit import ReplayError, replay_decision
from .debate_check import Api, city_name, seed_features, task_rows, wait_for_states

DECIDED = ("outcome", "recommended_property_id", "runner_up_property_id", "decision_rule_applied", "missing_agents")
DEADLOCK_LISTINGS = (("twin-a", 100, ["wifi", "kitchen"]), ("twin-b", 100, ["wifi", "kitchen"]), ("pricier", 140, ["wifi"]))
SAFE_HOST = {"host_cancel_rate": 0.02, "cleanliness_complaint_rate": 0.01, "response_rate": 97.0, "response_time": 60}
AUDITOR_SETUPS = {
    "safer-rival": (
        ("leader", 190, 4.6, 120, ["kitchen", "parking", "wifi"],
         {"host_cancel_rate": 0.2, "cleanliness_complaint_rate": 0.2, "response_rate": 97.0, "response_time": 2000}),
        ("rival", 150, 0.0, 0, ["parking", "pool", "wifi", "workspace"], SAFE_HOST),
    ),
    "no-safe-shortlist": (
        ("leader", 170, 5.0, 20, ["kitchen", "pool", "wifi", "workspace"],
         {"host_cancel_rate": 0.2, "cleanliness_complaint_rate": 0.3, "response_rate": 60.0, "response_time": 2000}),
        ("rival", 130, 0.0, 0, ["kitchen", "parking", "wifi", "workspace"], SAFE_HOST),
    ),
}


def without_auditor(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    finals = [row for row in rows if row.get("event_type") == "ai.results.final"]
    if len(finals) != 1:
        raise ReplayError(f"expected one stored final result, found {len(finals)}")
    final = finals[0]
    inputs = final["payload"].get("decision_inputs")
    if not isinstance(inputs, dict):
        raise ReplayError("final result has no decision_inputs")
    by_key = {row.get("idempotency_key"): row for row in rows}

    def field(message_id: Any, name: str) -> Any:
        row = by_key.get(message_id)
        return row["payload"].get(name) if row and isinstance(row.get("payload"), dict) else None

    trimmed = {
        **inputs,
        "vote_message_ids": {agent: ref for agent, ref in inputs["vote_message_ids"].items() if agent != "auditor"},
        "challenge_message_ids": [ref for ref in inputs["challenge_message_ids"] if field(ref, "to_agent") != "auditor"],
        "response_message_ids": [ref for ref in inputs["response_message_ids"] if field(ref, "agent") != "auditor"],
    }
    replaced = {**final, "payload": {**final["payload"], "decision_inputs": trimmed}}
    return [row for row in rows if row is not final] + [replaced]


def decided(final: dict[str, Any]) -> dict[str, Any]:
    return {name: final.get(name) for name in DECIDED}


def messages(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [{"seq": row.get("seq"), "message_id": row.get("idempotency_key"), "event_type": row.get("event_type"),
             "timestamp": row.get("timestamp"), "payload": row.get("payload")} for row in rows]


def auditor_case(database, task_id: str) -> dict[str, Any]:
    task = database["ai_tasks"].find_one({"task_id": task_id}, {"_id": 0})
    if task is None:
        raise ReplayError(f"task {task_id} was not found")
    pool = database["property_pools"].find_one({"pool_id": task.get("pool_id")}, {"_id": 0}) or {}
    rows = task_rows(database, task)
    with_auditor = replay_decision(pool, rows)
    stored = next(row["payload"] for row in rows if row.get("event_type") == "ai.results.final")
    no_auditor = replay_decision(pool, without_auditor(rows))
    return {
        "task_id": task_id,
        "trace_id": task["trace_id"],
        "stored": decided(stored),
        "replayed_with_auditor": decided(with_auditor),
        "replayed_without_auditor": decided(no_auditor),
        "replay_matches_stored": decided(with_auditor) == decided(stored),
        "auditor_changed_recommendation":
            with_auditor["recommended_property_id"] != no_auditor["recommended_property_id"],
        "messages": messages(rows),
    }


def scan(database) -> dict[str, Any]:
    checked, skipped, changed = 0, [], []
    for final in database["debate_messages"].find({"event_type": "ai.results.final"}, {"task_id": 1}):
        try:
            case = auditor_case(database, final["task_id"])
        except ReplayError as exc:
            skipped.append({"task_id": final["task_id"], "reason": str(exc)})
            continue
        checked += 1
        if case["auditor_changed_recommendation"]:
            changed.append({key: case[key] for key in ("task_id", "trace_id", "replayed_with_auditor",
                                                        "replayed_without_auditor")})
    return {"debates_checked": checked, "skipped": skipped, "auditor_changed_recommendation": changed}


def deadlock_run(database, args: argparse.Namespace) -> dict[str, Any]:
    import httpx

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    check_in = date.today() + timedelta(days=args.days_ahead)
    check_out = check_in + timedelta(days=3)
    city = city_name(3)
    text = (f"Looking for a place in {city} for 2 guests from {check_in.isoformat()} to "
            f"{check_out.isoformat()} under $150 per night with wifi and kitchen")
    with httpx.Client(timeout=15.0) as client:
        api = Api(client, args.user_url, args.property_url, args.ai_url)
        host = api.person("host", {"name": f"B5 Host {run_id}"}, run_id)
        guest = api.person("guest", {"first_name": "Deadlock", "last_name": f"Check{run_id[-6:]}"}, run_id)
        names = {}
        for label, price, amenities in DEADLOCK_LISTINGS:
            created = api.post(f"{api.property_url}/properties/create", {
                "title": f"B5 {label} listing in {city}",
                "description": "Listing created for the deadlock case.",
                "property_type": "APARTMENT",
                "address_line": f"{price} Deadlock Street",
                "city": city,
                "state": "CA",
                "capacity": 4,
                "bedrooms": 1,
                "bathrooms": 1,
                "nightly_price": price,
                "cleaning_fee": 20,
                "amenities": amenities,
            }, token=host["token"], expect=201)
            names[created["property_id"]] = label
        seed_features(database, list(names), host["id"])
        submitted = api.post(f"{api.ai_url}/ai/requests", {"request_text": text, "inject_fault": "delay:risk:30"},
                             token=guest["token"], key=f"b5-{uuid.uuid4()}", expect=202)
        task_id = submitted["task_id"]
        [state] = wait_for_states(api, [guest], [task_id], args.timeout)
    task = database["ai_tasks"].find_one({"task_id": task_id}, {"_id": 0})
    rows = task_rows(database, task)
    final = next((row["payload"] for row in rows if row.get("event_type") == "ai.results.final"), None)
    return {
        "run_id": run_id,
        "request_text": text,
        "inject_fault": "delay:risk:30",
        "listings": {label: property_id for property_id, label in names.items()},
        "task_id": task_id,
        "trace_id": task["trace_id"] if task else None,
        "state": state,
        "final": final,
        "messages": messages(rows),
    }


def host_features(property_id: str, host: dict[str, Any]) -> dict[str, Any]:
    return {"property_id": property_id, "host_id": f"host-b5-{property_id}", "host_stay_count": 30,
            "cleanliness_review_count": 30, **host, "source": "b5-constructed", "updated_datetime": datetime.now(UTC)}


def set_ratings(ratings: dict[str, tuple[float, int]]) -> None:
    import os

    import pymysql

    connection = pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"), port=int(os.getenv("MYSQL_PORT", "3307")), user="property_svc",
        password=os.getenv("PROPERTY_DB_PASSWORD", "dev_property_pw"), database="property_db", connect_timeout=3,
    )
    try:
        with connection.cursor() as cursor:
            for property_id, (rating, reviews) in ratings.items():
                if (rating, reviews) == (0, 0):
                    continue
                changed = cursor.execute(
                    "UPDATE properties SET rating = %s, review_count = %s WHERE property_id = %s AND title LIKE %s",
                    (rating, reviews, property_id, "B5 %"),
                )
                if changed != 1:
                    raise RuntimeError(f"could not set the test rating on {property_id}")
        connection.commit()
    finally:
        connection.close()


def auditor_run(database, args: argparse.Namespace) -> dict[str, Any]:
    import httpx

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    check_in = date.today() + timedelta(days=args.days_ahead)
    check_out = check_in + timedelta(days=3)
    city = city_name(5)
    text = (f"Looking for a place in {city} for 2 guests from {check_in.isoformat()} to "
            f"{check_out.isoformat()} under $200 per night with wifi")
    with httpx.Client(timeout=15.0) as client:
        api = Api(client, args.user_url, args.property_url, args.ai_url)
        host = api.person("host", {"name": f"B5 Host {run_id}"}, run_id)
        guest = api.person("guest", {"first_name": "Auditor", "last_name": f"Check{run_id[-6:]}"}, run_id)
        listings, ratings = {}, {}
        for label, price, rating, reviews, amenities, host_risk in AUDITOR_SETUPS[args.setup]:
            created = api.post(f"{api.property_url}/properties/create", {
                "title": f"B5 {label} listing in {city}",
                "description": "Listing created for an auditor case.",
                "property_type": "APARTMENT",
                "address_line": f"{price} Auditor Street",
                "city": city,
                "state": "CA",
                "capacity": 4,
                "bedrooms": 1,
                "bathrooms": 1,
                "nightly_price": price,
                "cleaning_fee": 20,
                "amenities": amenities,
            }, token=host["token"], expect=201)
            property_id = created["property_id"]
            listings[label] = property_id
            ratings[property_id] = (rating, reviews)
            database["property_features"].update_one({"property_id": property_id},
                                                     {"$set": host_features(property_id, host_risk)}, upsert=True)
        set_ratings(ratings)
        submitted = api.post(f"{api.ai_url}/ai/requests", {"request_text": text}, token=guest["token"],
                             key=f"b5-{uuid.uuid4()}", expect=202)
        [state] = wait_for_states(api, [guest], [submitted["task_id"]], args.timeout)
    case = auditor_case(database, submitted["task_id"])
    return {"run_id": run_id, "setup": args.setup, "request_text": text, "state": state, "listings": listings,
            "listing_facts": {label: {"nightly_price": price, "rating": rating, "review_count": reviews,
                                      "amenities": amenities, "host": host_risk}
                              for label, price, rating, reviews, amenities, host_risk in AUDITOR_SETUPS[args.setup]},
            **case}


def main(argv: list[str] | None = None) -> int:
    from pymongo import MongoClient

    from ..config import load_settings

    parser = argparse.ArgumentParser(prog="python -m app.harness.case_check")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("scan")
    auditor = commands.add_parser("auditor")
    auditor.add_argument("task_id")
    deadlock = commands.add_parser("deadlock")
    constructed = commands.add_parser("auditor-run")
    constructed.add_argument("setup", choices=sorted(AUDITOR_SETUPS))
    for command in (deadlock, constructed):
        command.add_argument("--timeout", type=float, default=90.0)
        command.add_argument("--days-ahead", type=int, default=180)
        command.add_argument("--user-url", default="http://127.0.0.1:8001")
        command.add_argument("--property-url", default="http://127.0.0.1:8002")
        command.add_argument("--ai-url", default="http://127.0.0.1:8007")
    for command in (auditor, deadlock, constructed, commands.choices["scan"]):
        command.add_argument("--output")
    args = parser.parse_args(argv)
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        database = client[settings.mongo_db]
        if args.command == "scan":
            result = scan(database)
        elif args.command == "auditor":
            result = auditor_case(database, args.task_id)
        elif args.command == "deadlock":
            result = deadlock_run(database, args)
        else:
            result = auditor_run(database, args)
    finally:
        client.close()
    text = json.dumps(result, indent=2, default=str)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    shown = {key: value for key, value in result.items() if key != "messages"}
    print(json.dumps(shown, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
