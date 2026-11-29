"""The synthetic feature seed for the risk agent (US-27): deterministic, valid for the agent, never over real data."""
from __future__ import annotations

import os

import pytest
from app.agents.risk import RiskAgent
from app.agents.seed_features import SOURCE, make_features, seed_from_pool
from app.harness.guard import ActionGuard
from app.harness.runner import AgentRunner, Context
from platform_kit.steplog import StepLogger
from test_risk_agent import (
    POOL_ID,
    TASK_ID,
    TRACE_ID,
    FakeLookup,
    FakePublisher,
    parsed_event,
    pool_with,
    property_item,
)


class FakeCollection:
    def __init__(self, documents=()):
        self.documents = {d["property_id"] if "property_id" in d else d["pool_id"]: dict(d) for d in documents}

    def find_one(self, query, projection=None):
        key = query.get("property_id") or query.get("pool_id")
        found = self.documents.get(key)
        return dict(found) if found is not None else None

    def update_one(self, query, update, upsert=False):
        key = query["property_id"]
        self.documents[key] = self.documents.get(key, {}) | update["$set"]


class FakeDatabase(dict):
    pass


def database(pool, features=()):
    return FakeDatabase(property_pools=FakeCollection([pool]), property_features=FakeCollection(features))


def test_the_same_property_always_gets_the_same_features_and_they_say_they_are_synthetic():
    assert make_features("property-7", "host-1") == make_features("property-7", "host-1")
    assert make_features("property-7", "host-1") != make_features("property-8", "host-1")
    assert make_features("property-7", "host-1")["source"] == SOURCE


def test_seeded_features_are_valid_for_the_agent_and_exercise_every_status():
    ids = [f"property-{n:04d}" for n in range(200)]
    pool = pool_with([property_item(i, price=100 + n % 7) for n, i in enumerate(ids)])
    context = Context(
        {"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID, "state": "IN_DEBATE"}, set(ids), ActionGuard("risk")
    )

    class Reader:
        def get_pool(self, pool_id):
            return pool

        def get_features(self, property_ids):
            return [make_features(i, "host-1") for i in property_ids]

    [output] = RiskAgent(Reader()).handle(parsed_event(pool), context)
    assert len(output.payload["ranking"]) == 10  # the agent returns the ten safest of the 200
    docs = [make_features(i, "host-1") for i in ids]
    assert any(d["host_stay_count"] < 5 for d in docs)  # too little history to judge
    assert any(d["host_stay_count"] >= 5 and d["host_cancel_rate"] >= 0.10 for d in docs)
    assert any(d["cleanliness_review_count"] >= 5 and d["cleanliness_complaint_rate"] >= 0.10 for d in docs)
    assert any(d["response_rate"] < 80 for d in docs) and any(d["response_time"] > 1440 for d in docs)
    assert any(d["host_stay_count"] >= 5 and d["host_cancel_rate"] < 0.10 for d in docs)  # and plenty are clean
    assert all(0 <= d["host_cancel_rate"] <= 1 and 0 <= d["response_rate"] <= 100 for d in docs)


def test_seeding_a_pool_writes_one_document_per_property_and_is_repeatable():
    pool = pool_with([property_item("property-1", host_id="host-1"), property_item("property-2", host_id="host-2")])
    db = database(pool)
    first = seed_from_pool(db, POOL_ID)
    again = seed_from_pool(db, POOL_ID)
    assert [d["property_id"] for d in first] == ["property-1", "property-2"]
    assert [{k: v for k, v in d.items()} for d in first] == [{k: v for k, v in d.items()} for d in again]
    assert set(db["property_features"].documents) == {"property-1", "property-2"}
    assert db["property_features"].documents["property-2"]["host_id"] == "host-2"


def test_dry_run_writes_nothing_and_real_data_is_never_overwritten():
    pool = pool_with([property_item("property-1"), property_item("property-2")])
    real = {"property_id": "property-1", "host_id": "host-1", "host_cancel_rate": 0.5, "source": "analytics"}
    db = database(pool, [real])
    assert [d["property_id"] for d in seed_from_pool(db, POOL_ID, dry_run=True)] == ["property-2"]
    assert set(db["property_features"].documents) == {"property-1"}
    seed_from_pool(db, POOL_ID)
    assert db["property_features"].documents["property-1"] == real
    assert db["property_features"].documents["property-2"]["source"] == SOURCE


def test_a_missing_pool_or_a_property_without_an_id_is_refused():
    with pytest.raises(SystemExit, match="not found"):
        seed_from_pool(database(pool_with([property_item()])), "pool-other")
    no_id = pool_with([{"nightly_price": 100, "amenities": []}])
    with pytest.raises(SystemExit, match="property_id"):
        seed_from_pool(database(no_id), POOL_ID)


def test_a_pool_whose_properties_carry_no_host_gets_a_synthetic_host_per_property():
    """Real pools come from search results, which do not include the host: the seed must still work on them."""
    pool = pool_with([{"property_id": "property-1", "nightly_price": 100, "amenities": []}])
    db = database(pool)
    [written] = seed_from_pool(db, POOL_ID)
    assert written["host_id"] == "host-synthetic-property-1" and written["source"] == SOURCE
    assert db["property_features"].documents["property-1"]["host_id"] == "host-synthetic-property-1"


def test_seed_then_the_real_mongo_reader_then_the_agent_gives_an_opinion_the_harness_accepts():
    from pymongo import MongoClient

    try:
        url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
        client = MongoClient(url, serverSelectionTimeoutMS=1500, tz_aware=True)
        client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"MongoDB not reachable: {exc}")
    from app.agents.risk_access import MongoRiskDataReader

    db = client["risk_seed_test"]
    db.drop_collection("property_pools")
    db.drop_collection("property_features")
    ids = ["property-1", "property-2", "property-3"]
    pool = pool_with([property_item(i, price=100 + n) for n, i in enumerate(ids)])
    db["property_pools"].insert_one(dict(pool))
    assert len(seed_from_pool(db, POOL_ID)) == 3
    publisher, steps = FakePublisher(), []
    runner = AgentRunner(
        RiskAgent(MongoRiskDataReader(db)), FakeLookup(pool), publisher,
        StepLogger("agent-risk", steps.append), deadline_s=15.0,
    )
    runner.handle(parsed_event(pool))
    [(topic, envelope)] = publisher.sent
    assert topic == "debate.round.0" and [step["status"] for step in steps] == ["PUBLISHED"]
    assert {item["property_id"] for item in envelope["payload"]["ranking"]} == set(ids)
    db.drop_collection("property_pools")
    db.drop_collection("property_features")
