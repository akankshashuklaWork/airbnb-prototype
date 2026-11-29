from __future__ import annotations

from app.agents.auditor import AuditorAgent
from app.harness.guard import ActionGuard
from app.harness.runner import Context


class Evidence:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def get_messages(self, task_id, trace_id, message_ids):
        self.calls.append((task_id, trace_id, message_ids))
        return self.rows


def challenge(target="auditor", gap=0.02):
    return {
        "event_type": "debate.round.1.challenge",
        "trace_id": "trace-1",
        "payload": {
            "task_id": "task-1",
            "challenge_id": "challenge-audit",
            "to_agent": target,
            "subject_property_id": "leader",
            "rival_property_id": "rival",
            "consolidated_ranking": [
                {"property_id": "leader", "avg_score": 0.8},
                {"property_id": "rival", "avg_score": 0.8 - gap},
            ],
            "evidence_refs": ["opinion-risk"],
        },
    }


def context():
    return Context(
        {"task_id": "task-1", "trace_id": "trace-1", "pool_id": "pool-1"},
        {"leader", "rival"},
        ActionGuard("auditor"),
    )


def risk_opinion(leader_score=0.5, rival_score=0.5, signals=None, factors=None, flags=None):
    return {
        "agent": "risk",
        "ranking": [
            {"property_id": "leader", "score": leader_score, "signals": signals or [], "factors": factors or {},
             "flags": flags or []},
            {"property_id": "rival", "score": rival_score, "signals": [], "factors": {}, "flags": []},
        ],
    }


def test_auditor_switches_to_a_near_tied_safer_alternative():
    agent = AuditorAgent(Evidence([{"idempotency_key": "opinion-risk", "event_type": "debate.round.0.opinion",
                                   "payload": risk_opinion(0.4, 0.8)}]))

    response, ballot = [item.payload for item in agent.handle(challenge(), context())]

    assert ballot["vote"] == "SWITCH" and ballot["chosen_property_id"] == "rival"
    assert response["factors_considered"]["findings"][0]["rule"] == "near_tied_safer_alternative_is_not_ignored"


def test_auditor_challenges_an_insufficient_data_signal_used_as_a_penalty():
    signal = {"name": "cleanliness_complaints", "status": "INSUFFICIENT_DATA"}
    agent = AuditorAgent(Evidence([{
        "idempotency_key": "opinion-risk",
        "event_type": "debate.round.0.opinion",
        "payload": risk_opinion(0.5, 0.5, [signal], {"cleanliness_complaints": 0.2},
                               ["cleanliness_complaints"]),
    }]))

    response, ballot = [item.payload for item in agent.handle(challenge(gap=0.2), context())]

    assert ballot["vote"] == "ABSTAIN" and ballot["chosen_property_id"] is None
    assert response["factors_considered"]["findings"][0] == {
        "rule": "insufficient_data_is_not_negative_evidence",
        "property_id": "leader",
        "signal": "cleanliness_complaints",
    }


def test_auditor_keeps_the_leader_when_neither_rule_finds_a_supported_issue():
    agent = AuditorAgent(Evidence([{"idempotency_key": "opinion-risk", "event_type": "debate.round.0.opinion",
                                   "payload": risk_opinion(0.7, 0.6)}]))

    _, ballot = [item.payload for item in agent.handle(challenge(gap=0.2), context())]

    assert ballot["vote"] == "KEEP" and ballot["chosen_property_id"] == "leader"


def test_auditor_can_vote_when_the_pool_has_no_rival_candidate():
    msg = challenge()
    del msg["payload"]["rival_property_id"]
    agent = AuditorAgent(Evidence([{"idempotency_key": "opinion-risk", "event_type": "debate.round.0.opinion",
                                   "payload": risk_opinion(0.7, 0.6)}]))

    _, ballot = [item.payload for item in agent.handle(msg, context())]

    assert ballot["vote"] == "KEEP" and ballot["chosen_property_id"] == "leader"


def test_auditor_abstains_when_risk_evidence_does_not_cover_both_properties():
    agent = AuditorAgent(Evidence([{"idempotency_key": "opinion-risk", "event_type": "debate.round.0.opinion",
                                   "payload": risk_opinion(0.7, None)}]))

    _, ballot = [item.payload for item in agent.handle(challenge(), context())]

    assert ballot["vote"] == "ABSTAIN" and ballot["chosen_property_id"] is None


def test_auditor_ignores_challenges_addressed_to_another_agent():
    evidence = Evidence([])
    agent = AuditorAgent(evidence)

    assert agent.handle(challenge("risk"), context()) == []
    assert evidence.calls == []
