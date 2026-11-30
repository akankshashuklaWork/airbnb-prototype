from __future__ import annotations

import os
from datetime import UTC, datetime

import pytest
from app.domain.debate_audit import ReplayError, replay_decision
from app.harness.case_check import auditor_case, decided, scan, without_auditor
from test_concurrent_debates import run_concurrent_debates, scenario


@pytest.fixture(scope="module")
def debate():
    tasks, pools, features = scenario(datetime.now(UTC))
    world, _ = run_concurrent_debates(tasks[:1], pools[:1], features)
    rows = sorted(world.rows, key=lambda row: row["seq"])
    return tasks[0], pools[0], rows


def test_without_auditor_drops_only_the_auditor_and_does_not_mark_it_missing(debate):
    task, pool, rows = debate
    trimmed = without_auditor(rows)
    final = next(row for row in trimmed if row["event_type"] == "ai.results.final")
    inputs = final["payload"]["decision_inputs"]
    by_key = {row["idempotency_key"]: row for row in rows}
    assert "auditor" not in inputs["vote_message_ids"]
    assert {"matcher", "risk", "value"} <= set(inputs["vote_message_ids"])
    assert all(by_key[ref]["payload"]["to_agent"] != "auditor" for ref in inputs["challenge_message_ids"])
    assert all(by_key[ref]["payload"]["agent"] != "auditor" for ref in inputs["response_message_ids"])
    replayed = replay_decision(pool, trimmed)
    assert "auditor" not in replayed["missing_agents"]
    assert replayed["outcome"] != "PARTIAL"
    original = next(row for row in rows if row["event_type"] == "ai.results.final")
    assert "auditor" in original["payload"]["decision_inputs"]["vote_message_ids"]


def test_without_auditor_needs_exactly_one_final_with_its_inputs(debate):
    _, _, rows = debate
    with pytest.raises(ReplayError, match="one stored final"):
        without_auditor([row for row in rows if row["event_type"] != "ai.results.final"])
    broken = [{**row, "payload": {key: value for key, value in row["payload"].items() if key != "decision_inputs"}}
              if row["event_type"] == "ai.results.final" else row for row in rows]
    with pytest.raises(ReplayError, match="decision_inputs"):
        without_auditor(broken)


def test_decided_keeps_the_decision_fields_only():
    final = {"outcome": "CONSENSUS", "recommended_property_id": "p1", "runner_up_property_id": "p2",
             "decision_rule_applied": "rule", "missing_agents": [], "rationale": ["x"]}
    assert decided(final) == {key: final[key] for key in
                              ("outcome", "recommended_property_id", "runner_up_property_id",
                               "decision_rule_applied", "missing_agents")}


@pytest.fixture()
def database(debate):
    from pymongo import MongoClient

    try:
        client = MongoClient(os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018"), serverSelectionTimeoutMS=1500,
                             tz_aware=True)
        client.admin.command("ping")
    except Exception as exc:
        pytest.skip(f"MongoDB not reachable: {exc}")
    db = client["case_check_test"]
    for name in ("ai_tasks", "property_pools", "debate_messages"):
        db.drop_collection(name)
    task, pool, rows = debate
    db["ai_tasks"].insert_one(dict(task))
    db["property_pools"].insert_one(dict(pool))
    db["debate_messages"].insert_many([dict(row) for row in rows])
    yield db
    for name in ("ai_tasks", "property_pools", "debate_messages"):
        db.drop_collection(name)
    client.close()


def test_auditor_case_and_scan_on_real_mongo(database, debate):
    task, _, rows = debate
    case = auditor_case(database, task["task_id"])
    assert case["replay_matches_stored"] is True
    assert case["trace_id"] == task["trace_id"]
    assert len(case["messages"]) == len(rows)
    assert case["auditor_changed_recommendation"] == (
        case["replayed_with_auditor"]["recommended_property_id"]
        != case["replayed_without_auditor"]["recommended_property_id"])
    result = scan(database)
    assert result["debates_checked"] == 1 and result["skipped"] == []
    with pytest.raises(ReplayError, match="was not found"):
        auditor_case(database, "task-missing")
