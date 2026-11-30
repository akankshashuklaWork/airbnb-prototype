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


def setup_debate(name, n):
    from app.harness.case_check import AUDITOR_SETUPS
    from test_concurrent_debates import CHECK_IN, CHECK_OUT, candidate, feature

    task_id, trace_id = f"task-b5-setup-{n}", f"trace-b5-setup-{n:08d}"
    properties, features = [], {}
    for label, price, rating, reviews, amenities, host in AUDITOR_SETUPS[name]:
        property_id = f"prop-{name}-{label}"
        properties.append(candidate(property_id, "Testville", price, rating, reviews, amenities))
        features[property_id] = feature(property_id, cancel=host["host_cancel_rate"],
                                        complaints=host["cleanliness_complaint_rate"], rate=host["response_rate"],
                                        minutes=host["response_time"])
    requirements = {"city": "Testville", "check_in": CHECK_IN, "check_out": CHECK_OUT, "nights": 3, "guests": 2,
                    "max_price_per_night": 200, "min_rating": None, "required_amenities": ["wifi"],
                    "property_types": [], "soft_preferences": []}
    task = {"task_id": task_id, "trace_id": trace_id, "state": "PLANNING", "pool_id": f"pool-{task_id}", "options": {}}
    pool = {"pool_id": f"pool-{task_id}", "task_id": task_id, "trace_id": trace_id,
            "created_at": datetime.now(UTC).isoformat(), "requirements": requirements, "properties": properties}
    return task, pool, features


@pytest.mark.parametrize("name, outcome", [("safer-rival", "RESOLVED_BY_RULE"), ("no-safe-shortlist", "NO_MATCH")])
def test_each_constructed_setup_makes_the_auditor_change_the_recommendation(name, outcome):
    task, pool, features = setup_debate(name, 1 if name == "safer-rival" else 2)
    world, _ = run_concurrent_debates([task], [pool], features)
    rows = sorted(world.rows, key=lambda row: row["seq"])
    votes = {row["payload"]["agent"]: row["payload"]["vote"] for row in rows
             if row["event_type"] == "debate.round.2.vote"}
    assert votes == {"matcher": "KEEP", "risk": "SWITCH", "value": "KEEP", "auditor": "SWITCH"}
    with_auditor, no_auditor = replay_decision(pool, rows), replay_decision(pool, without_auditor(rows))
    assert with_auditor["outcome"] == outcome and no_auditor["outcome"] == "CONSENSUS"
    assert no_auditor["recommended_property_id"] == f"prop-{name}-leader"
    expected = f"prop-{name}-rival" if outcome == "RESOLVED_BY_RULE" else None
    assert with_auditor["recommended_property_id"] == expected


def test_every_constructed_listing_meets_the_request_so_search_returns_it():
    from app.harness.case_check import AUDITOR_SETUPS

    for listings in AUDITOR_SETUPS.values():
        assert all(price <= 200 and "wifi" in amenities for _, price, _, _, amenities, _ in listings)


def test_host_features_keep_the_given_host_signals_and_name_their_source():
    from app.harness.case_check import SAFE_HOST, host_features

    document = host_features("property-1", SAFE_HOST)
    assert {key: document[key] for key in SAFE_HOST} == SAFE_HOST
    assert document["source"] == "b5-constructed" and document["host_id"] == "host-b5-property-1"
    assert (document["host_stay_count"], document["cleanliness_review_count"]) == (30, 30)


def test_set_ratings_skips_unrated_listings_and_fails_when_a_row_is_not_updated(monkeypatch):
    import sys
    import types

    from app.harness.case_check import set_ratings

    calls = []

    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def execute(self, sql, params):
            calls.append(params)
            return 0 if params[2] == "missing" else 1

    class Connection:
        def cursor(self):
            return Cursor()

        def commit(self):
            calls.append("commit")

        def close(self):
            pass

    monkeypatch.setitem(sys.modules, "pymysql", types.SimpleNamespace(connect=lambda **_: Connection()))
    set_ratings({"rated": (4.6, 120), "new": (0.0, 0)})
    assert calls == [(4.6, 120, "rated", "B5 %"), "commit"]
    with pytest.raises(RuntimeError, match="missing"):
        set_ratings({"missing": (5.0, 20)})
