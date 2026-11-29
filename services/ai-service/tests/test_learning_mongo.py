"""The real MongoLearningStore (US-40 version registry) against a real MongoDB: promote, rollback, races and the index.

The other learning tests use an in-memory stand-in for the store, so the code that actually updates MongoDB is tested here.
It uses its own database (`learning_test`) and skips when MongoDB is not reachable.
"""
from __future__ import annotations

import os
import threading
from datetime import UTC, datetime, timedelta

import pytest
from app.store.learning import MongoLearningStore, VersionConflict, VersionNotFound


@pytest.fixture()
def store():
    from pymongo import MongoClient

    try:
        url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
        client = MongoClient(url, serverSelectionTimeoutMS=1500, tz_aware=True)
        client.admin.command("ping")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"MongoDB not reachable: {exc}")
    database = client["learning_test"]
    for name in ("agent_versions", "feedback"):
        database.drop_collection(name)
    registry = MongoLearningStore(database)
    registry.ensure_indexes()
    yield registry
    for name in ("agent_versions", "feedback"):
        database.drop_collection(name)
    client.close()


def candidate(version_id, agent="matcher", *, evaluation=True, age_seconds=0):
    created = datetime.now(UTC) - timedelta(seconds=age_seconds)
    version = {"version_id": version_id, "agent": agent, "status": "CANDIDATE", "created_datetime": created}
    if evaluation:
        accuracy = {"candidate": 0.9, "previous": 0.8, "baseline": 0.5}
        version["evaluation"] = {name: {"accuracy": value} for name, value in accuracy.items()}
    return version


def status(store, version_id):
    return store.versions.find_one({"version_id": version_id})["status"]


def test_promote_supersedes_the_active_version_and_rollback_restores_it(store):
    for version_id in ("v1", "v2"):
        store.add_candidate(candidate(version_id))
    assert store.promote("v1")["status"] == "ACTIVE"
    promoted = store.promote("v2")
    assert (status(store, "v1"), promoted["status"], promoted["previous_version_id"]) == ("SUPERSEDED", "ACTIVE", "v1")
    restored = store.rollback("v2")
    assert restored["version_id"] == "v1" and (status(store, "v1"), status(store, "v2")) == ("ACTIVE", "ROLLED_BACK")


def test_a_rolled_back_or_active_version_cannot_be_promoted_again(store):
    for version_id in ("v1", "v2"):
        store.add_candidate(candidate(version_id))
    store.promote("v1")
    store.promote("v2")
    store.rollback("v2")
    with pytest.raises(VersionConflict, match="Only a candidate"):
        store.promote("v2")
    with pytest.raises(VersionConflict, match="Only a candidate"):
        store.promote("v1")


def test_rollback_needs_an_active_version_with_a_previous_one(store):
    store.add_candidate(candidate("v1"))
    store.add_candidate(candidate("v2"))
    with pytest.raises(VersionConflict, match="currently active"):
        store.rollback("v1")
    store.promote("v1")
    with pytest.raises(VersionConflict, match="no previous version"):
        store.rollback("v1")
    with pytest.raises(VersionNotFound):
        store.rollback("v-unknown")


def test_a_candidate_must_carry_evaluation_against_the_previous_version_and_the_baseline(store):
    with pytest.raises(VersionConflict, match="evaluation results"):
        store.add_candidate(candidate("v1", evaluation=False))
    partial = candidate("v2")
    partial["evaluation"].pop("baseline")
    store.versions.insert_one(partial)
    with pytest.raises(VersionConflict, match="previous version and baseline"):
        store.promote("v2")
    assert status(store, "v2") == "CANDIDATE"


def test_versions_of_different_agents_are_independent(store):
    store.add_candidate(candidate("m1", "matcher"))
    store.add_candidate(candidate("r1", "risk"))
    store.promote("m1")
    store.promote("r1")
    assert (status(store, "m1"), status(store, "r1")) == ("ACTIVE", "ACTIVE")


def test_the_index_allows_only_one_active_version_per_agent(store):
    from pymongo.errors import DuplicateKeyError

    store.versions.insert_one({"version_id": "a", "agent": "matcher", "status": "ACTIVE"})
    with pytest.raises(DuplicateKeyError):
        store.versions.insert_one({"version_id": "b", "agent": "matcher", "status": "ACTIVE"})
    store.versions.insert_one({"version_id": "c", "agent": "matcher", "status": "SUPERSEDED"})


def test_promotions_at_the_same_moment_never_leave_two_active_versions(store):
    ids = [f"c{n}" for n in range(6)]
    for version_id in ids:
        store.add_candidate(candidate(version_id))
    outcomes = []

    def promote(version_id):
        try:
            store.promote(version_id)
            outcomes.append("ok")
        except Exception as exc:  # noqa: BLE001
            outcomes.append(type(exc).__name__)

    threads = [threading.Thread(target=promote, args=(version_id,)) for version_id in ids]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert store.versions.count_documents({"agent": "matcher", "status": "ACTIVE"}) == 1
    assert set(outcomes) <= {"ok", "VersionConflict", "DuplicateKeyError"} and "ok" in outcomes


def test_feedback_is_stored_with_its_trace_and_listed_versions_are_newest_first(store):
    store.save_feedback({"feedback_id": "f1", "task_id": "t1", "trace_id": "tr1", "guest_id": "g1", "recommendation": "p1",
                         "decision": "INCORRECT", "reason": "too far", "created_datetime": datetime.now(UTC)})
    assert store.feedback.find_one({"feedback_id": "f1"})["trace_id"] == "tr1"
    store.add_candidate(candidate("old", age_seconds=60))
    store.add_candidate(candidate("new"))
    assert [version["version_id"] for version in store.list_versions()] == ["new", "old"]
