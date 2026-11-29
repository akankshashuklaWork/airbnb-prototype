from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from app.agents.chair_store import MongoChairStore, validate_vote_for_challenge
from platform_kit import PermanentError
from pymongo import MongoClient


@pytest.fixture
def chair_store():
    url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
    client = MongoClient(url, serverSelectionTimeoutMS=1500, tz_aware=True)
    try:
        client.admin.command("ping")
    except Exception as exc:
        client.close()
        pytest.skip(f"MongoDB not reachable: {exc}")
    database = client[f"chair_test_{uuid.uuid4().hex}"]
    store = MongoChairStore(database)
    store.ensure_indexes()
    task_id, trace_id = f"task-{uuid.uuid4().hex}", f"trace-{uuid.uuid4().hex}"
    database["ai_tasks"].insert_one({
        "task_id": task_id,
        "trace_id": trace_id,
        "state": "IN_DEBATE",
        "created_datetime": datetime.now(UTC),
        "state_history": [{"state": "IN_DEBATE"}],
    })
    yield store, database, task_id, trace_id
    client.drop_database(database.name)
    client.close()


def test_chair_state_initializes_once_and_records_only_one_opinion_per_agent(chair_store):
    store, _, task_id, trace_id = chair_store
    now = datetime.now(UTC).replace(microsecond=0)

    first = store.initialize(task_id, trace_id, "pool-1", now, now + timedelta(seconds=15))
    repeated = store.initialize(task_id, trace_id, "pool-1", now + timedelta(seconds=1),
                                now + timedelta(seconds=16))
    store.record_opinion(task_id, "matcher", {"agent": "matcher"}, "opinion-1", now, now)
    store.record_opinion(task_id, "matcher", {"agent": "matcher"}, "opinion-2", now, now)

    assert first["chair"]["started_at"] == repeated["chair"]["started_at"] == now
    assert store.get(task_id)["chair"]["opinions"]["matcher"]["message_id"] == "opinion-1"


def test_pending_outputs_are_persisted_and_acknowledged_idempotently(chair_store):
    store, _, task_id, trace_id = chair_store
    now = datetime.now(UTC)
    store.initialize(task_id, trace_id, "pool-1", now, now)
    outputs = [{
        "idempotency_key": "challenge-1",
        "event_type": "debate.round.1.challenge",
        "payload": {"challenge_id": "challenge-1"},
    }]

    assert store.set_pending(task_id, "COLLECTING_OPINIONS", "COLLECTING_VOTES", outputs, now)
    assert not store.set_pending(task_id, "COLLECTING_OPINIONS", "COLLECTING_VOTES", outputs, now)
    assert len(store.pending()) == 1
    store.acknowledge(task_id, ["challenge-1"])
    store.acknowledge(task_id, ["challenge-1"])

    assert store.pending() == []
    assert store.get(task_id)["chair"]["phase"] == "COLLECTING_VOTES"


def test_round_two_responses_and_votes_are_scoped_to_the_active_chair_phase(chair_store):
    store, _, task_id, trace_id = chair_store
    now = datetime.now(UTC)
    store.initialize(task_id, trace_id, "pool-1", now, now)
    challenge = {
        "challenge_id": "challenge-1",
        "to_agent": "matcher",
        "subject_property_id": "property-1",
        "rival_property_id": "property-2",
    }
    store.set_pending(task_id, "COLLECTING_OPINIONS", "COLLECTING_VOTES", [{
        "idempotency_key": "challenge-1",
        "event_type": "debate.round.1.challenge",
        "payload": challenge,
    }], now, {"chair.challenges": [challenge], "deadlines.round2": now + timedelta(seconds=10)})
    response = {"agent": "matcher", "challenge_id": "challenge-1", "answer": "reason"}
    vote = {"agent": "matcher", "vote": "KEEP", "chosen_property_id": "property-1"}

    store.record_round2(task_id, "debate.round.2.response", response, now, now)
    store.record_round2(task_id, "debate.round.2.vote", vote, now, now)

    state = store.get(task_id)["chair"]
    assert state["responses"]["challenge-1"] == response
    assert state["votes"]["matcher"] == vote


@pytest.mark.parametrize(("vote", "choice"), [
    ("KEEP", "leader"),
    ("SWITCH", "rival"),
    ("ABSTAIN", None),
])
def test_vote_must_follow_its_issued_challenge_rule(vote, choice):
    validate_vote_for_challenge(
        {"vote": vote, "chosen_property_id": choice},
        {"subject_property_id": "leader", "rival_property_id": "rival"},
    )


@pytest.mark.parametrize(("vote", "choice"), [
    ("KEEP", "rival"),
    ("SWITCH", "leader"),
    ("SWITCH", None),
    ("ABSTAIN", "leader"),
])
def test_vote_cannot_choose_a_property_inconsistent_with_its_challenge(vote, choice):
    with pytest.raises(PermanentError):
        validate_vote_for_challenge(
            {"vote": vote, "chosen_property_id": choice},
            {"subject_property_id": "leader", "rival_property_id": "rival"},
        )


def test_switch_vote_is_rejected_when_the_challenge_has_no_rival():
    with pytest.raises(PermanentError):
        validate_vote_for_challenge(
            {"vote": "SWITCH", "chosen_property_id": "leader"},
            {"subject_property_id": "leader"},
        )


def test_audit_switch_may_name_an_ignored_property_other_than_the_rival():
    challenge = {"kind": "AUDIT", "subject_property_id": "leader", "rival_property_id": "rival"}
    for choice in ("rival", "ignored"):
        validate_vote_for_challenge({"vote": "SWITCH", "chosen_property_id": choice}, challenge)
    validate_vote_for_challenge(
        {"vote": "SWITCH", "chosen_property_id": "ignored"},
        {"kind": "AUDIT", "subject_property_id": "leader"},
    )


@pytest.mark.parametrize("choice", ["leader", None, ""])
def test_audit_switch_cannot_name_the_leader_or_nothing(choice):
    with pytest.raises(PermanentError):
        validate_vote_for_challenge(
            {"vote": "SWITCH", "chosen_property_id": choice},
            {"kind": "AUDIT", "subject_property_id": "leader", "rival_property_id": "rival"},
        )


def test_analysis_agent_switch_still_must_name_its_rival():
    with pytest.raises(PermanentError):
        validate_vote_for_challenge(
            {"vote": "SWITCH", "chosen_property_id": "ignored"},
            {"kind": "DISAGREEMENT", "subject_property_id": "leader", "rival_property_id": "rival"},
        )
