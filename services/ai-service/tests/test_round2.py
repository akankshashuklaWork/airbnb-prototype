from __future__ import annotations

from app.agents.round2 import respond_and_vote
from app.harness.guard import ActionGuard
from app.harness.runner import Context

IDS = ["opinion-matcher", "opinion-risk", "opinion-value"]


class Evidence:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def get_messages(self, task_id, trace_id, message_ids):
        self.calls.append((task_id, trace_id, message_ids))
        return self.rows


def opinion(agent, ranking, confidence=0.8):
    return {
        "agent": agent,
        "top1": ranking[0]["property_id"],
        "confidence": confidence,
        "ranking": ranking,
    }


def envelope(target="matcher"):
    return {
        "event_type": "debate.round.1.challenge",
        "trace_id": "trace-1",
        "payload": {
            "task_id": "task-1",
            "challenge_id": "challenge-1",
            "to_agent": target,
            "subject_property_id": "property-leader",
            "rival_property_id": "property-rival",
            "evidence_refs": IDS,
        },
    }


def context():
    return Context(
        {"task_id": "task-1", "trace_id": "trace-1", "pool_id": "pool-1"},
        {"property-leader", "property-rival"},
        ActionGuard("matcher"),
    )


def evidence(confidence=0.8, include_risk=True):
    rows = [{
        "idempotency_key": "opinion-matcher",
        "event_type": "debate.round.0.opinion",
        "payload": opinion("matcher", [
            {"property_id": "property-rival", "score": 0.9},
            {"property_id": "property-leader", "score": 0.8},
        ], confidence),
    }, {
        "idempotency_key": "opinion-value",
        "event_type": "debate.round.0.opinion",
        "payload": opinion("value", [
            {"property_id": "property-leader", "score": 0.8},
            {"property_id": "property-rival", "score": 0.7},
        ]),
    }]
    if include_risk:
        rows.append({
            "idempotency_key": "opinion-risk",
            "event_type": "debate.round.0.opinion",
            "payload": opinion("risk", [
                {"property_id": "property-rival", "score": 0.8},
                {"property_id": "property-leader", "score": 0.4},
            ]),
        })
    return rows


def test_agent_switches_only_when_leader_safety_and_alternative_score_meet_rule():
    reader = Evidence(evidence())

    outputs = respond_and_vote("matcher", envelope(), context(), reader)

    assert [item.event_type for item in outputs] == ["debate.round.2.response", "debate.round.2.vote"]
    response, vote = [item.payload for item in outputs]
    assert response["agent"] == "matcher" and response["evidence_refs"] == IDS
    assert vote["vote"] == "SWITCH" and vote["chosen_property_id"] == "property-rival"
    assert vote["evidence_refs"] == IDS


def test_agent_abstains_when_confidence_is_below_threshold():
    reader = Evidence(evidence(confidence=0.39))

    _, vote = [item.payload for item in respond_and_vote("matcher", envelope(), context(), reader)]

    assert vote["vote"] == "ABSTAIN" and vote["chosen_property_id"] is None


def test_agent_abstains_when_risk_evidence_is_missing():
    reader = Evidence(evidence(include_risk=False))

    _, vote = [item.payload for item in respond_and_vote("matcher", envelope(), context(), reader)]

    assert vote["vote"] == "ABSTAIN" and vote["chosen_property_id"] is None


def test_agent_can_vote_when_the_pool_has_no_alternative_candidate():
    reader = Evidence(evidence())
    msg = envelope()
    del msg["payload"]["rival_property_id"]

    _, vote = [item.payload for item in respond_and_vote("matcher", msg, context(), reader)]

    assert vote["vote"] == "KEEP" and vote["chosen_property_id"] == "property-leader"


def test_agent_ignores_challenges_addressed_to_another_agent():
    reader = Evidence(evidence())

    assert respond_and_vote("matcher", envelope("risk"), context(), reader) == []
    assert reader.calls == []
