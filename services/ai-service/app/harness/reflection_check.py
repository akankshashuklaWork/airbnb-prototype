from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from .debate_check import Api, city_name, seed_features, wait_for_states
from .version_check import agent_opinion, final_result, wait_for_opinion

LISTINGS = (("over-budget", 120, ["wifi", "kitchen"]), ("within-budget", 90, []), ("mid", 95, ["wifi"]))
AGENTS = ("matcher", "risk")


def summary(opinion: dict[str, Any] | None, names: dict[str, str]) -> dict[str, Any] | None:
    if opinion is None:
        return None
    reflection = opinion["reflection"]
    return {
        "agent_version": opinion["agent_version"],
        "top1": names.get(opinion["top1"], opinion["top1"]),
        "ranking": [{"listing": names.get(item["property_id"], item["property_id"]), "score": item["score"]}
                    for item in opinion["ranking"]],
        "reflection": {
            **reflection,
            "revision": {
                **reflection["revision"],
                "dropped": [names.get(item, item) for item in reflection["revision"]["dropped"]],
            } if "revision" in reflection else None,
        },
    }


def run_command(database, args: argparse.Namespace) -> dict[str, Any]:
    import httpx

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    check_in = date.today() + timedelta(days=args.days_ahead)
    check_out = check_in + timedelta(days=3)
    city = city_name(1)
    text = (f"Looking for a place in {city} for 2 guests from {check_in.isoformat()} to "
            f"{check_out.isoformat()} under $100 per night with wifi and kitchen")
    with httpx.Client(timeout=15.0) as client:
        api = Api(client, args.user_url, args.property_url, args.ai_url)
        host = api.person("host", {"name": f"B2 Host {run_id}"}, run_id)
        guest = api.person("guest", {"first_name": "Reflection", "last_name": f"Check{run_id[-6:]}"}, run_id)
        names = {}
        for label, price, amenities in LISTINGS:
            created = api.post(f"{api.property_url}/properties/create", {
                "title": f"B2 {label} listing in {city}",
                "description": "Listing created for the reflection check.",
                "property_type": "APARTMENT",
                "address_line": f"{price} Reflection Street",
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
        submitted = api.post(f"{api.ai_url}/ai/requests", {"request_text": text}, token=guest["token"],
                             key=f"b2-{uuid.uuid4()}", expect=202)
        task_id = submitted["task_id"]
        [state] = wait_for_states(api, [guest], [task_id], args.timeout)
    for agent in AGENTS:
        wait_for_opinion(database, task_id, agent, 5.0)
    task = database["ai_tasks"].find_one({"task_id": task_id}, {"_id": 0, "trace_id": 1})
    pool = database["property_pools"].find_one({"task_id": task_id}, {"_id": 0, "requirements": 1})
    final = final_result(database, task_id)
    opinions = {agent: summary(agent_opinion(database, task_id, agent), names) for agent in AGENTS}
    return {
        "run_id": run_id,
        "label": args.label,
        "request_text": text,
        "parsed_budget": pool["requirements"].get("max_price_per_night") if pool else None,
        "listings": {label: {"property_id": property_id} for property_id, label in names.items()},
        "task_id": task_id,
        "trace_id": task["trace_id"] if task else None,
        "state": state,
        "opinions": opinions,
        "final_recommendation": names.get(final["recommended_property_id"]) if final else None,
    }


def main(argv: list[str] | None = None) -> int:
    from pymongo import MongoClient

    from ..config import load_settings

    parser = argparse.ArgumentParser(prog="python -m app.harness.reflection_check")
    parser.add_argument("--label", required=True)
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--days-ahead", type=int, default=160)
    parser.add_argument("--user-url", default="http://127.0.0.1:8001")
    parser.add_argument("--property-url", default="http://127.0.0.1:8002")
    parser.add_argument("--ai-url", default="http://127.0.0.1:8007")
    parser.add_argument("--output")
    args = parser.parse_args(argv)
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
    print(text)
    complete = result["state"] in ("AWAITING_APPROVAL", "COMPLETED") and all(result["opinions"].values())
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
