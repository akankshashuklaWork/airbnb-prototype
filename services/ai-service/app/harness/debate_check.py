from __future__ import annotations

import argparse
import json
import secrets
import string
import sys
import threading
import time
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from ..domain.debate_audit import check_task

FINAL_STATES = {"AWAITING_APPROVAL", "COMPLETED", "FAILED", "TIMED_OUT"}
CITY_WORDS = ("Corvale", "Ostrava", "Quillmont", "Brindle", "Harrowgate", "Selwyn")


def task_rows(database, task: dict[str, Any]) -> list[dict[str, Any]]:
    query = {"$or": [{"task_id": task["task_id"]}, {"trace_id": task["trace_id"]}]}
    return list(database["debate_messages"].find(query, {"_id": 0}).sort("seq", 1))


def check_stored_task(database, task_id: str) -> dict[str, Any]:
    task = database["ai_tasks"].find_one({"task_id": task_id}, {"_id": 0})
    if task is None:
        return {"task_id": task_id, "isolated": False, "violations": [{"code": "TASK_MISSING"}], "replay": None}
    pool_id = task.get("pool_id") or f"pool-{task_id}"
    pool = database["property_pools"].find_one({"pool_id": pool_id}, {"_id": 0})
    return check_task(task, pool, task_rows(database, task))


def summarize(reports: list[dict[str, Any]]) -> dict[str, Any]:
    replayed = [report for report in reports if report.get("replay") is not None]
    return {
        "tasks_checked": len(reports),
        "isolated": sum(1 for report in reports if report.get("isolated")),
        "replayed": len(replayed),
        "replay_matches": sum(1 for report in replayed if report["replay"]["matches"]),
    }


def audit_command(database, task_ids: list[str], recent: int) -> dict[str, Any]:
    if not task_ids:
        cursor = database["ai_tasks"].find(
            {"result_message_id": {"$ne": None}}, {"_id": 0, "task_id": 1}
        ).sort("created_datetime", -1).limit(recent)
        task_ids = [row["task_id"] for row in cursor]
    reports = [check_stored_task(database, task_id) for task_id in task_ids]
    return {"summary": summarize(reports), "reports": reports}


class Api:
    def __init__(self, client, user_url: str, property_url: str, ai_url: str):
        self.client = client
        self.user_url, self.property_url, self.ai_url = user_url, property_url, ai_url

    def post(self, url: str, body: dict[str, Any], token: str | None = None, key: str | None = None,
             expect: int = 200) -> dict[str, Any]:
        headers = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if key:
            headers["Idempotency-Key"] = key
        response = self.client.post(url, json=body, headers=headers)
        if response.status_code != expect:
            raise RuntimeError(f"{url} answered {response.status_code}: {response.text[:300]}")
        return response.json()["data"]

    def get(self, url: str, token: str) -> dict[str, Any]:
        response = self.client.get(url, headers={"Authorization": f"Bearer {token}"})
        if response.status_code != 200:
            raise RuntimeError(f"{url} answered {response.status_code}: {response.text[:300]}")
        return response.json()["data"]

    def person(self, role: str, profile: dict[str, Any], run_id: str) -> dict[str, Any]:
        email = f"{role}.us31.{run_id}.{uuid.uuid4().hex[:6]}@example.test"
        password = f"Us31-{uuid.uuid4()}"
        self.post(f"{self.user_url}/{role}s/create", {**profile, "email": email, "password": password}, expect=201)
        login = self.post(f"{self.user_url}/auth/login", {"email": email, "password": password, "role": role})
        return {"token": login["token"], "id": login["user"]["id"]}


def city_name(index: int) -> str:
    suffix = "".join(secrets.choice(string.ascii_lowercase) for _ in range(6))
    return f"{CITY_WORDS[index % len(CITY_WORDS)]} {suffix.capitalize()}"


LISTINGS = (
    (120, ["wifi", "kitchen"]),
    (95, ["wifi"]),
    (160, ["wifi", "kitchen", "pool"]),
    (110, ["wifi", "parking"]),
)


def create_listings(api: Api, host: dict[str, Any], city: str) -> list[str]:
    ids = []
    for index, (price, amenities) in enumerate(LISTINGS):
        created = api.post(f"{api.property_url}/properties/create", {
            "title": f"US-31 listing {index + 1} in {city}",
            "description": "Listing created for the US-31 concurrent debate check.",
            "property_type": "APARTMENT",
            "address_line": f"{31 + index} Trace Street",
            "city": city,
            "state": "CA",
            "capacity": 4,
            "bedrooms": 1,
            "bathrooms": 1,
            "nightly_price": price,
            "cleaning_fee": 20,
            "amenities": amenities,
        }, token=host["token"], expect=201)
        ids.append(created["property_id"])
    return ids


def seed_features(database, property_ids: list[str], host_id: str) -> None:
    from ..agents.seed_features import make_features

    for property_id in property_ids:
        document = {**make_features(property_id, host_id), "updated_datetime": datetime.now(UTC)}
        database["property_features"].update_one(
            {"property_id": property_id}, {"$setOnInsert": document}, upsert=True
        )


def submit_together(api: Api, guests: list[dict[str, Any]], texts: list[str]) -> list[dict[str, Any]]:
    barrier = threading.Barrier(len(texts))
    results: list[Any] = [None] * len(texts)

    def submit(index: int) -> None:
        barrier.wait()
        try:
            results[index] = {
                "submitted_at": datetime.now(UTC).isoformat(),
                **api.post(
                    f"{api.ai_url}/ai/requests",
                    {"request_text": texts[index]},
                    token=guests[index]["token"],
                    key=f"us31-{uuid.uuid4()}",
                    expect=202,
                ),
            }
        except Exception as exc:
            results[index] = exc

    threads = [threading.Thread(target=submit, args=(index,)) for index in range(len(texts))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    failures = [result for result in results if isinstance(result, Exception)]
    if failures:
        raise RuntimeError(f"submitting the requests failed: {failures}")
    return results


def wait_for_states(api: Api, guests: list[dict[str, Any]], task_ids: list[str], timeout: float) -> list[str]:
    deadline = time.monotonic() + timeout
    states = [""] * len(task_ids)
    while time.monotonic() < deadline:
        for index, task_id in enumerate(task_ids):
            if states[index] not in FINAL_STATES:
                states[index] = api.get(f"{api.ai_url}/ai/tasks/{task_id}", guests[index]["token"])["state"]
        if all(state in FINAL_STATES for state in states):
            return states
        time.sleep(0.25)
    return states


def debate_window(rows: list[dict[str, Any]]) -> tuple[datetime, datetime] | None:
    times = [row["timestamp"] for row in rows if isinstance(row.get("timestamp"), datetime)]
    if not times:
        return None
    return min(times).astimezone(UTC), max(times).astimezone(UTC)


def forge_foreign_vote(database, bootstrap: str, target: dict[str, Any], foreign_property: str) -> str:
    from event_contracts import make_envelope
    from platform_kit import ValidatingProducer

    key = f"debate.round.2.vote-{target['task_id']}-contamination-{uuid.uuid4().hex[:8]}"
    payload = {
        "task_id": target["task_id"],
        "round": 2,
        "agent": "matcher",
        "vote": "SWITCH",
        "chosen_property_id": foreign_property,
        "reason": "Contamination test message naming a property from another debate.",
        "evidence_refs": [f"debate.round.0.opinion-{target['task_id']}-matcher"],
    }
    envelope = make_envelope(
        "debate.round.2.vote", "ai_task", target["task_id"], payload,
        actor_id="agent-matcher", idempotency_key=key, trace_id=target["trace_id"],
    )
    producer = ValidatingProducer(bootstrap, "us31-contamination-check")
    producer.publish("debate.round.2", envelope, flush=True)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if database["debate_messages"].find_one({"idempotency_key": key}, {"_id": 1}):
            return key
        time.sleep(0.25)
    raise RuntimeError("the recorder did not store the contamination message within 30 seconds")


def run_command(database, args: argparse.Namespace) -> dict[str, Any]:
    import httpx

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    check_in = date.today() + timedelta(days=args.days_ahead)
    check_out = check_in + timedelta(days=3)
    report: dict[str, Any] = {"run_id": run_id, "debates_per_round": args.debates, "rounds": []}
    with httpx.Client(timeout=15.0) as client:
        api = Api(client, args.user_url, args.property_url, args.ai_url)
        host = api.person("host", {"name": f"US-31 Host {run_id}"}, run_id)
        guests = [
            api.person("guest", {"first_name": f"Guest{index + 1}", "last_name": f"Us{run_id[-6:]}"}, run_id)
            for index in range(args.debates)
        ]
        cities = [city_name(index) for index in range(args.debates)]
        listings = {city: create_listings(api, host, city) for city in cities}
        seed_features(database, [item for ids in listings.values() for item in ids], host["id"])
        texts = [
            f"Looking for a place in {city} for 2 guests from {check_in.isoformat()} to "
            f"{check_out.isoformat()} under ${150 + 10 * index} per night with wifi"
            for index, city in enumerate(cities)
        ]
        all_reports = []
        for round_index in range(args.rounds):
            submitted = submit_together(api, guests, texts)
            task_ids = [item["task_id"] for item in submitted]
            states = wait_for_states(api, guests, task_ids, args.timeout)
            time.sleep(0.5)
            reports = [check_stored_task(database, task_id) for task_id in task_ids]
            windows = []
            for task_id in task_ids:
                task = database["ai_tasks"].find_one({"task_id": task_id}, {"_id": 0})
                window = debate_window(task_rows(database, task)) if task else None
                windows.append(window)
            overlapping = all(windows) and max(item[0] for item in windows) < min(item[1] for item in windows)
            report["rounds"].append({
                "round": round_index + 1,
                "task_ids": task_ids,
                "cities": cities,
                "states": states,
                "submitted_at": [item["submitted_at"] for item in submitted],
                "debate_windows": [
                    [item[0].isoformat(), item[1].isoformat()] if item else None for item in windows
                ],
                "all_debates_overlap_in_time": bool(overlapping),
                "reports": reports,
            })
            all_reports.extend(reports)
        report["summary"] = summarize(all_reports)
        if args.contamination:
            first_round = report["rounds"][0]
            target_id, other_id = first_round["task_ids"][0], first_round["task_ids"][-1]
            target = database["ai_tasks"].find_one({"task_id": target_id}, {"_id": 0})
            other_pool = database["property_pools"].find_one({"task_id": other_id}, {"_id": 0})
            foreign_property = other_pool["properties"][0]["property_id"]
            before = check_stored_task(database, target_id)
            key = forge_foreign_vote(database, args.kafka_bootstrap, target, foreign_property)
            after = check_stored_task(database, target_id)
            report["contamination"] = {
                "target_task_id": target_id,
                "foreign_property_id": foreign_property,
                "forged_message_id": key,
                "violations_before": before["violations"],
                "violations_after": after["violations"],
                "detected": any(item["code"] == "PROPERTY_FOREIGN" for item in after["violations"]),
                "replay_after": after["replay"],
            }
    return report


def main(argv: list[str] | None = None) -> int:
    from pymongo import MongoClient

    from ..config import load_settings

    parser = argparse.ArgumentParser(prog="python -m app.harness.debate_check")
    commands = parser.add_subparsers(dest="command", required=True)
    audit = commands.add_parser("audit")
    audit.add_argument("task_ids", nargs="*")
    audit.add_argument("--recent", type=int, default=50)
    audit.add_argument("--output")
    run = commands.add_parser("run")
    run.add_argument("--debates", type=int, default=3)
    run.add_argument("--rounds", type=int, default=1)
    run.add_argument("--timeout", type=float, default=90.0)
    run.add_argument("--days-ahead", type=int, default=120)
    run.add_argument("--contamination", action="store_true")
    run.add_argument("--user-url", default="http://127.0.0.1:8001")
    run.add_argument("--property-url", default="http://127.0.0.1:8002")
    run.add_argument("--ai-url", default="http://127.0.0.1:8007")
    run.add_argument("--output")
    args = parser.parse_args(argv)
    settings = load_settings()
    client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=settings.mongo_timeout_ms, tz_aware=True)
    try:
        database = client[settings.mongo_db]
        if args.command == "audit":
            result = audit_command(database, args.task_ids, args.recent)
        else:
            args.kafka_bootstrap = settings.kafka_bootstrap
            result = run_command(database, args)
    finally:
        client.close()
    text = json.dumps(result, indent=2, default=str)
    if args.output:
        Path(args.output).parent.mkdir(parents=True, exist_ok=True)
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(json.dumps(result["summary"], indent=2))
    if "contamination" in result:
        print(json.dumps({key: result["contamination"][key] for key in ("detected", "replay_after")}, indent=2))
    summary = result["summary"]
    ok = (
        summary["tasks_checked"] > 0
        and summary["isolated"] == summary["tasks_checked"]
        and summary["replay_matches"] == summary["replayed"] == summary["tasks_checked"]
    )
    if "contamination" in result:
        ok = ok and result["contamination"]["detected"] and result["contamination"]["replay_after"]["matches"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
