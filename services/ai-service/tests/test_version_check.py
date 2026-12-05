from __future__ import annotations

import argparse
import os

import pytest
from app.harness.version_check import PLANS, agent_opinion, final_result, main, registry, run_command


@pytest.fixture()
def database():
    from pymongo import MongoClient

    try:
        url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
        client = MongoClient(url, serverSelectionTimeoutMS=1500, tz_aware=True)
        client.admin.command("ping")
    except Exception as exc:
        pytest.skip(f"MongoDB not reachable: {exc}")
    db = client["version_check_test"]
    for name in ("agent_versions", "debate_messages"):
        db.drop_collection(name)
    yield db
    for name in ("agent_versions", "debate_messages"):
        db.drop_collection(name)
    client.close()


def test_main_refuses_to_run_without_a_reviewer_token(monkeypatch, capsys):
    monkeypatch.delenv("AI_REVIEWER_TOKEN", raising=False)
    assert main([]) == 2
    assert "AI_REVIEWER_TOKEN" in capsys.readouterr().err


@pytest.mark.parametrize("agent", sorted(PLANS))
@pytest.mark.parametrize("problem", ["none", "other_id", "other_weights"])
def test_the_check_only_starts_from_the_fixed_active_version(database, agent, problem):
    plan = PLANS[agent]
    if problem == "other_id":
        database["agent_versions"].insert_one(
            {"version_id": f"{agent}-v9", "agent": agent, "status": "ACTIVE", "weights": plan.fixed_weights})
    if problem == "other_weights":
        database["agent_versions"].insert_one(
            {"version_id": plan.default_version, "agent": agent, "status": "ACTIVE", "weights": plan.candidate_weights})
    with pytest.raises(RuntimeError, match=f"must be {plan.default_version} with the fixed weights"):
        run_command(database, argparse.Namespace(agent=agent))
    assert database["agent_versions"].count_documents({"status": "CANDIDATE"}) == 0


def test_it_reads_the_matcher_opinion_the_final_result_and_the_registry(database):
    database["debate_messages"].insert_many([
        {"task_id": "task-1", "event_type": "debate.round.0.opinion", "payload": {"agent": "value", "top1": "a"}},
        {"task_id": "task-1", "event_type": "debate.round.0.opinion", "payload": {"agent": "matcher", "top1": "b"}},
        {"task_id": "task-1", "event_type": "ai.results.final", "payload": {"recommended_property_id": "a"}},
        {"task_id": "task-2", "event_type": "debate.round.0.opinion", "payload": {"agent": "matcher", "top1": "c"}},
    ])
    database["agent_versions"].insert_many([
        {"version_id": "value-v1", "agent": "value", "status": "ACTIVE", "weights": {}},
        {"version_id": "matcher-v2", "agent": "matcher", "status": "SUPERSEDED", "weights": {}},
        {"version_id": "matcher-v1", "agent": "matcher", "status": "ACTIVE", "weights": {}},
    ])
    assert agent_opinion(database, "task-1", "matcher")["top1"] == "b"
    assert agent_opinion(database, "task-1", "value")["top1"] == "a"
    assert agent_opinion(database, "task-3", "matcher") is None
    assert final_result(database, "task-1") == {"recommended_property_id": "a"}
    assert final_result(database, "task-2") is None
    assert [row["version_id"] for row in registry(database, "matcher")] == ["matcher-v1", "matcher-v2"]
    assert [row["version_id"] for row in registry(database, "value")] == ["value-v1"]


@pytest.mark.parametrize("agent", sorted(PLANS))
def test_each_plan_changes_the_agent_scores_and_flips_the_top_choice_only_where_it_can(agent):
    from app.agents.matcher import MatcherAgent
    from app.agents.value import ValueAgent
    from test_agents import pool_with, property_item
    from test_versions import FakeVersionReader, active, opinion

    plan = PLANS[agent]
    agent_type = {"matcher": MatcherAgent, "value": ValueAgent}[agent]
    pool = pool_with([
        property_item(item.label, price=item.price, amenities=list(item.amenities), rating=item.rating or 0,
                      review_count=item.review_count or 0)
        for item in plan.listings
    ], {"max_price_per_night": None})
    before = opinion(agent_type, FakeVersionReader({agent: active(plan.default_version, agent, plan.fixed_weights)}), pool)
    after = opinion(agent_type, FakeVersionReader({agent: active(f"{agent}-v2", agent, plan.candidate_weights)}), pool)
    assert before["ranking"] != after["ranking"]
    assert (before["top1"] != after["top1"]) is plan.flips_top_choice


def test_every_plan_listing_has_the_amenities_the_check_requests():
    for plan in PLANS.values():
        for listing in plan.listings:
            assert {"wifi", "kitchen"} <= set(listing.amenities), listing
