from __future__ import annotations

import os
from datetime import UTC, datetime

import pytest
from app.agents import matcher as matcher_module
from app.agents import value as value_module
from app.agents.matcher import MatcherAgent
from app.agents.value import ValueAgent
from app.agents.versions import MongoVersionReader, active_weights, ensure_default_version, weights_problem
from app.harness.guard import ActionGuard, ActionNotPermitted
from app.harness.runner import AgentRunner, Context
from app.store.learning import MongoLearningStore
from platform_kit import PermanentError
from platform_kit.steplog import StepLogger
from test_agents import (
    POOL_ID,
    TASK_ID,
    TRACE_ID,
    FakeLookup,
    FakePoolReader,
    FakePublisher,
    parsed_event,
    pool_with,
    property_item,
)

MATCHER_V2 = {"price_fit": 0.8, "amenity_fit": 0.1, "rating_fit": 0.1}
VALUE_V2 = {"rating_price_ratio": 0.8, "amenity_extras": 0.1, "review_confidence": 0.1}
CASES = {
    "matcher": (MatcherAgent, matcher_module.DEFAULT_VERSION, matcher_module.WEIGHTS, MATCHER_V2),
    "value": (ValueAgent, value_module.DEFAULT_VERSION, value_module.WEIGHTS, VALUE_V2),
}


class FakeVersionReader:
    def __init__(self, versions=None):
        self.versions = dict(versions or {})
        self.calls = []

    def active(self, agent):
        self.calls.append(agent)
        return self.versions.get(agent)


def tension_pool():
    return pool_with([
        property_item("cheap", price=80, amenities=[]),
        property_item("roomy", price=160, amenities=["wifi", "kitchen", "pool", "gym"]),
    ], {"max_price_per_night": None})


def context(agent_name):
    task = {"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID, "state": "IN_DEBATE"}
    return Context(task, {"cheap", "roomy"}, ActionGuard(agent_name))


def opinion(agent_type, reader, pool=None):
    pool = pool or tension_pool()
    agent = agent_type(FakePoolReader(pool), None, reader)
    [output] = agent.handle(parsed_event(pool), context(agent.name))
    return output.payload


def active(version_id, agent, weights):
    return {"version_id": version_id, "agent": agent, "status": "ACTIVE", "weights": dict(weights)}


@pytest.mark.parametrize("agent", sorted(CASES))
def test_without_a_registry_the_fixed_weights_and_default_version_are_used(agent):
    agent_type, default_version, _, _ = CASES[agent]
    payload = opinion(agent_type, None)
    assert payload["agent_version"] == default_version
    assert payload["top1"] == "roomy"


@pytest.mark.parametrize("agent", sorted(CASES))
def test_no_active_version_falls_back_to_the_fixed_weights(agent):
    agent_type, default_version, _, _ = CASES[agent]
    reader = FakeVersionReader()
    assert opinion(agent_type, reader) == opinion(agent_type, None)
    assert reader.calls == [agent]


@pytest.mark.parametrize("agent", sorted(CASES))
def test_the_active_version_weights_change_the_ranking_and_its_id_is_recorded(agent):
    agent_type, default_version, defaults, candidate = CASES[agent]
    baseline = opinion(agent_type, FakeVersionReader({agent: active(default_version, agent, defaults)}))
    promoted = opinion(agent_type, FakeVersionReader({agent: active(f"{agent}-v2", agent, candidate)}))
    assert (baseline["agent_version"], baseline["top1"]) == (default_version, "roomy")
    assert (promoted["agent_version"], promoted["top1"]) == (f"{agent}-v2", "cheap")
    assert baseline == opinion(agent_type, None)
    for item in promoted["ranking"]:
        assert set(item["factors"]) == set(candidate)
        assert round(sum(item["factors"].values()), 6) == item["score"]
        assert 0 <= item["score"] <= 1


@pytest.mark.parametrize("agent", sorted(CASES))
@pytest.mark.parametrize("broken", [
    {"weights": None},
    {"weights": "heavy on price"},
    {"weights": {"price_fit": 1.0}},
    {"extra_key": True},
    {"sum": 0.9},
    {"negative": True},
    {"bool": True},
    {"nan": True},
    {"string": True},
    {"version_id": None},
    {"version_id": ""},
])
def test_an_unusable_active_version_falls_back_and_never_claims_its_id(agent, broken, caplog):
    agent_type, default_version, defaults, _ = CASES[agent]
    names = sorted(defaults)
    weights = {name: 1 / len(names) for name in names}
    weights[names[-1]] = 1 - sum(weights[name] for name in names[:-1])
    version = active(f"{agent}-broken", agent, weights)
    if "weights" in broken:
        version["weights"] = broken["weights"]
    if "extra_key" in broken:
        version["weights"] = {**weights, "surprise": 0.0}
    if "sum" in broken:
        version["weights"] = {name: value * broken["sum"] for name, value in weights.items()}
    if "negative" in broken:
        version["weights"] = {**weights, names[0]: -0.1, names[1]: weights[names[1]] + weights[names[0]] + 0.1}
    if "bool" in broken:
        version["weights"] = {**weights, names[0]: True}
    if "nan" in broken:
        version["weights"] = {**weights, names[0]: float("nan")}
    if "string" in broken:
        version["weights"] = {**weights, names[0]: "0.3"}
    if "version_id" in broken:
        version["version_id"] = broken["version_id"]
    with caplog.at_level("WARNING", logger="app.agents.versions"):
        payload = opinion(agent_type, FakeVersionReader({agent: version}))
    assert payload == opinion(agent_type, None)
    assert payload["agent_version"] == default_version
    assert "is not usable" in caplog.text


def test_weights_problem_accepts_exact_weights_and_names_each_defect():
    defaults = matcher_module.WEIGHTS
    assert weights_problem(dict(defaults), defaults) is None
    assert weights_problem({"price_fit": 1, "amenity_fit": 0, "rating_fit": 0}, defaults) is None
    assert weights_problem([], defaults) == "weights must be an object"
    assert "exactly" in weights_problem({"price_fit": 1.0}, defaults)
    assert weights_problem({**defaults, "price_fit": 1.5}, defaults) == "weight price_fit must be a number from 0 to 1"
    infinite = {**defaults, "price_fit": float("inf")}
    assert weights_problem(infinite, defaults) == "weight price_fit must be a number from 0 to 1"
    assert weights_problem({**defaults, "price_fit": 0.36}, defaults) == "weights must add up to 1"


@pytest.mark.parametrize("agent", ["matcher", "value"])
def test_round_zero_agents_may_read_versions_and_others_may_not(agent):
    ActionGuard(agent).check("read_versions")
    for other in ("parser", "risk", "auditor", "chair", "explainer"):
        with pytest.raises(ActionNotPermitted):
            ActionGuard(other).check("read_versions")


def test_reading_versions_goes_through_the_action_guard():
    reader = FakeVersionReader({"matcher": active("matcher-v2", "matcher", MATCHER_V2)})
    task = {"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID, "state": "IN_DEBATE"}
    with pytest.raises(ActionNotPermitted):
        active_weights(reader, Context(task, set(), ActionGuard("risk")), "matcher", "matcher-v1", matcher_module.WEIGHTS)
    assert reader.calls == []


@pytest.mark.parametrize("agent", sorted(CASES))
def test_the_published_opinion_passes_the_harness_checks_and_carries_the_version(agent):
    agent_type, _, _, candidate = CASES[agent]
    pool = tension_pool()
    reader = FakeVersionReader({agent: active(f"{agent}-v2", agent, candidate)})
    runner_agent = agent_type(FakePoolReader(pool), None, reader)
    publisher = FakePublisher()
    steps = []
    logger = StepLogger(f"agent-{agent}", steps.append)
    runner = AgentRunner(runner_agent, FakeLookup(pool), publisher, logger, deadline_s=15)
    runner.handle(parsed_event(pool))
    [(topic, envelope)] = publisher.sent
    assert topic == "debate.round.0"
    assert envelope["payload"]["agent_version"] == f"{agent}-v2"
    assert envelope["payload"]["top1"] == "cheap"
    assert [entry["status"] for entry in steps] == ["PUBLISHED"]


def test_the_round_two_challenge_path_does_not_read_versions():
    reader = FakeVersionReader({"matcher": active("matcher-v2", "matcher", MATCHER_V2)})
    agent = MatcherAgent(FakePoolReader(tension_pool()), None, reader)
    challenge = {**parsed_event(tension_pool()), "event_type": "debate.round.1.challenge"}
    with pytest.raises(PermanentError, match="evidence reader"):
        agent.handle(challenge, context("matcher"))
    assert reader.calls == []


@pytest.fixture()
def database():
    from pymongo import MongoClient

    try:
        url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
        client = MongoClient(url, serverSelectionTimeoutMS=1500, tz_aware=True)
        client.admin.command("ping")
    except Exception as exc:
        pytest.skip(f"MongoDB not reachable: {exc}")
    db = client["versions_test"]
    db.drop_collection("agent_versions")
    MongoLearningStore(db).ensure_indexes()
    yield db
    db.drop_collection("agent_versions")
    client.close()


def candidate_version(version_id, agent, weights):
    return {
        "version_id": version_id,
        "agent": agent,
        "status": "CANDIDATE",
        "weights": dict(weights),
        "created_datetime": datetime.now(UTC),
        "evaluation": {name: {"precision_at_10": None} for name in ("candidate", "previous", "baseline")},
    }


def test_seeding_the_default_version_is_idempotent_and_never_replaces_an_active_one(database):
    versions = database["agent_versions"]
    assert ensure_default_version(database, "matcher", "matcher-v1", matcher_module.WEIGHTS) is True
    assert ensure_default_version(database, "matcher", "matcher-v1", matcher_module.WEIGHTS) is False
    seeded = versions.find_one({"version_id": "matcher-v1"}, {"_id": 0})
    assert (seeded["agent"], seeded["status"], seeded["weights"]) == ("matcher", "ACTIVE", matcher_module.WEIGHTS)
    assert versions.count_documents({"agent": "matcher"}) == 1
    versions.insert_one(active("value-v7", "value", VALUE_V2))
    assert ensure_default_version(database, "value", "value-v1", value_module.WEIGHTS) is False
    assert versions.find_one({"version_id": "value-v1"}) is None


@pytest.mark.parametrize("agent", sorted(CASES))
def test_real_promote_changes_the_ranking_and_rollback_restores_it(database, agent):
    agent_type, default_version, defaults, candidate = CASES[agent]
    store = MongoLearningStore(database)
    reader = MongoVersionReader(database)
    ensure_default_version(database, agent, default_version, defaults)
    before = opinion(agent_type, reader)
    store.add_candidate(candidate_version(f"{agent}-v2", agent, candidate))
    assert opinion(agent_type, reader) == before
    store.promote(f"{agent}-v2")
    promoted = opinion(agent_type, reader)
    store.rollback(f"{agent}-v2")
    restored = opinion(agent_type, reader)
    assert (before["agent_version"], before["top1"]) == (default_version, "roomy")
    assert (promoted["agent_version"], promoted["top1"]) == (f"{agent}-v2", "cheap")
    assert restored == before
    assert before == opinion(agent_type, None)


def test_a_missing_registry_collection_falls_back_on_real_mongo(database):
    database.drop_collection("agent_versions")
    payload = opinion(MatcherAgent, MongoVersionReader(database))
    assert payload == opinion(MatcherAgent, None)
    assert payload["agent_version"] == "matcher-v1"


def test_concurrent_seeding_leaves_exactly_one_active_default(database):
    import threading

    barrier = threading.Barrier(6)
    results = []

    def seed():
        barrier.wait()
        results.append(ensure_default_version(database, "matcher", "matcher-v1", matcher_module.WEIGHTS))

    threads = [threading.Thread(target=seed) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert results.count(True) == 1
    assert database["agent_versions"].count_documents({"agent": "matcher", "status": "ACTIVE"}) == 1
