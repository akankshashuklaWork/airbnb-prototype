from __future__ import annotations

from app.agents.auditor import AuditorAgent
from app.agents.chair_decision import consolidated_ranking
from app.harness.guard import ActionGuard
from app.harness.runner import Context


class Evidence:
    def __init__(self, rows):
        self.rows = rows
        self.calls = []

    def get_messages(self, task_id, trace_id, message_ids):
        self.calls.append((task_id, trace_id, message_ids))
        return self.rows


def risk_opinion(leader_score=0.5, rival_score=0.5, signals=None, factors=None, flags=None):
    ranking = [{
        "property_id": "leader",
        "score": leader_score,
        "signals": signals or [],
        "factors": factors or {},
        "flags": flags or [],
    }]
    if rival_score is not None:
        ranking.append({
            "property_id": "rival",
            "score": rival_score,
            "signals": [],
            "factors": {},
            "flags": [],
        })
    return {"agent": "risk", "ranking": ranking}


def opinion(agent, leader_score, rival_score):
    return {
        "agent": agent,
        "ranking": [
            {"property_id": "leader", "score": leader_score, "factors": {}},
            {"property_id": "rival", "score": rival_score, "factors": {}},
        ],
    }


def audit_case(
    risk,
    gap=0.02,
    target_leader=0.8,
):
    risk_scores = {
        row["property_id"]: row["score"]
        for row in risk["ranking"]
    }
    target_rival = target_leader - gap

    def opinion_score(target, observed):
        return round((target * 3 - observed) / 2, 6)

    other_opinions = {
        agent: opinion(
            agent,
            opinion_score(target_leader, risk_scores.get("leader", 0)),
            opinion_score(target_rival, risk_scores.get("rival", 0)),
        )
        for agent in ("matcher", "value")
    }
    opinions = {**other_opinions, "risk": risk}
    ranking = consolidated_ranking(opinions)
    refs = [f"opinion-{agent}" for agent in sorted(opinions)]
    challenge = {
        "event_type": "debate.round.1.challenge",
        "trace_id": "trace-1",
        "actor_id": "agent-chair",
        "payload": {
            "task_id": "task-1",
            "challenge_id": "challenge-audit",
            "to_agent": "auditor",
            "subject_property_id": ranking[0]["property_id"],
            "rival_property_id": ranking[1]["property_id"],
            "consolidated_ranking": ranking,
            "evidence_refs": refs,
            "audit_context": {
                "pool_id": "pool-1",
                "requirements": {
                    "city": "San Jose",
                    "guests": 2,
                    "required_amenities": [],
                    "property_types": [],
                },
                "properties": [
                    {
                        "property_id": property_id,
                        "city": "San Jose",
                        "property_type": "APARTMENT",
                        "nightly_price": 100,
                        "capacity": 2,
                        "rating": 4.5,
                        "review_count": 10,
                        "amenities": [],
                    }
                    for property_id in ("leader", "rival")
                ],
            },
        },
    }
    rows = [
        {
            "idempotency_key": f"opinion-{agent}",
            "event_type": "debate.round.0.opinion",
            "payload": value,
        }
        for agent, value in opinions.items()
    ]
    return challenge, rows


def context():
    return Context(
        {"task_id": "task-1", "trace_id": "trace-1", "pool_id": "pool-1"},
        {"leader", "rival"},
        ActionGuard("auditor"),
    )


def test_auditor_switches_to_a_near_tied_safer_alternative():
    challenge, rows = audit_case(risk_opinion(0.4, 0.8))
    agent = AuditorAgent(Evidence(rows))

    response, ballot = [item.payload for item in agent.handle(challenge, context())]

    assert ballot["vote"] == "SWITCH" and ballot["chosen_property_id"] == "rival"
    assert response["factors_considered"]["fairness_verdict"] == "unfair"
    assert response["factors_considered"]["findings"][0]["rule"] == "near_tied_safer_alternative_is_not_ignored"


def test_auditor_challenges_an_insufficient_data_signal_used_as_a_penalty():
    signal = {"name": "cleanliness_complaints", "status": "INSUFFICIENT_DATA", "evidence": "Two reviews."}
    challenge, rows = audit_case(
        risk_opinion(0.5, 0.5, [signal], {"cleanliness_complaints": 0.2}, ["cleanliness_complaints"]),
        gap=0.2,
    )
    agent = AuditorAgent(Evidence(rows))

    response, ballot = [item.payload for item in agent.handle(challenge, context())]

    assert ballot["vote"] == "ABSTAIN" and ballot["chosen_property_id"] is None
    assert response["factors_considered"]["fairness_verdict"] == "unfair"
    assert response["factors_considered"]["findings"][-1] == {
        "rule": "insufficient_data_is_not_negative_evidence",
        "verdict": "unfair",
        "property_id": "leader",
        "signal": "cleanliness_complaints",
        "evidence": "Two reviews.",
    }


def test_auditor_keeps_the_leader_when_evidence_supports_an_acceptable_result():
    challenge, rows = audit_case(risk_opinion(0.7, 0.6), gap=0.2)
    agent = AuditorAgent(Evidence(rows))

    response, ballot = [item.payload for item in agent.handle(challenge, context())]

    assert ballot["vote"] == "KEEP" and ballot["chosen_property_id"] == "leader"
    assert response["factors_considered"]["fairness_verdict"] == "acceptable"


def test_auditor_can_vote_when_the_pool_has_no_rival_candidate():
    challenge, rows = audit_case(risk_opinion(0.7, 0.6))
    del challenge["payload"]["rival_property_id"]
    agent = AuditorAgent(Evidence(rows))

    _, ballot = [item.payload for item in agent.handle(challenge, context())]

    assert ballot["vote"] == "KEEP" and ballot["chosen_property_id"] == "leader"


def test_auditor_abstains_when_risk_evidence_does_not_cover_both_properties():
    challenge, rows = audit_case(risk_opinion(0.7, None), target_leader=0.6)
    agent = AuditorAgent(Evidence(rows))

    _, ballot = [item.payload for item in agent.handle(challenge, context())]

    assert ballot["vote"] == "ABSTAIN" and ballot["chosen_property_id"] is None


def test_auditor_returns_inconclusive_without_audit_context():
    challenge, rows = audit_case(risk_opinion())
    del challenge["payload"]["audit_context"]
    agent = AuditorAgent(Evidence(rows))

    response, ballot = [item.payload for item in agent.handle(challenge, context())]

    assert ballot["vote"] == "ABSTAIN"
    assert response["factors_considered"]["fairness_verdict"] == "inconclusive"


def test_auditor_switches_when_review_history_alone_changes_the_leader():
    risk = risk_opinion(0.8, 0.8)
    matcher = {
        "agent": "matcher",
        "ranking": [
            {"property_id": "leader", "score": 0.64, "factors": {
                "price_fit": 0.2,
                "amenity_fit": 0.2,
                "rating_fit": 0.24,
            }},
            {"property_id": "rival", "score": 0.65, "factors": {
                "price_fit": 0.2,
                "amenity_fit": 0.2,
                "rating_fit": 0.25,
            }},
        ],
    }
    high_review_confidence, low_review_confidence = 0.2 * 100 / 105, 0.2 / 6
    value = {
        "agent": "value",
        "ranking": [
            {"property_id": "leader", "score": 0.61 + high_review_confidence, "factors": {
                "rating_price_ratio": 0.61,
                "amenity_extras": 0.0,
                "review_confidence": high_review_confidence,
            }},
            {"property_id": "rival", "score": 0.61 + low_review_confidence, "factors": {
                "rating_price_ratio": 0.61,
                "amenity_extras": 0.0,
                "review_confidence": low_review_confidence,
            }},
        ],
    }
    opinions = {"matcher": matcher, "risk": risk, "value": value}
    ranking = consolidated_ranking(opinions)
    refs = [f"opinion-{agent}" for agent in sorted(opinions)]
    challenge = {
        "event_type": "debate.round.1.challenge",
        "trace_id": "trace-1",
        "actor_id": "agent-chair",
        "payload": {
            "task_id": "task-1",
            "challenge_id": "challenge-review",
            "to_agent": "auditor",
            "subject_property_id": ranking[0]["property_id"],
            "rival_property_id": ranking[1]["property_id"],
            "consolidated_ranking": ranking,
            "evidence_refs": refs,
            "audit_context": {
                "pool_id": "pool-1",
                "requirements": {
                    "city": "San Jose",
                    "guests": 2,
                    "max_price_per_night": 200,
                    "min_rating": 4.0,
                    "required_amenities": ["wifi"],
                    "property_types": [],
                },
                "properties": [
                    {
                        "property_id": "leader",
                        "city": "San Jose",
                        "property_type": "APARTMENT",
                        "nightly_price": 100,
                        "capacity": 2,
                        "rating": 4.5,
                        "review_count": 100,
                        "amenities": ["wifi"],
                    },
                    {
                        "property_id": "rival",
                        "city": "San Jose",
                        "property_type": "APARTMENT",
                        "nightly_price": 100,
                        "capacity": 2,
                        "rating": 4.5,
                        "review_count": 1,
                        "amenities": ["wifi"],
                    },
                ],
            },
        },
    }
    rows = [
        {
            "idempotency_key": f"opinion-{agent}",
            "event_type": "debate.round.0.opinion",
            "payload": payload,
        }
        for agent, payload in opinions.items()
    ]
    agent = AuditorAgent(Evidence(rows))

    response, ballot = [item.payload for item in agent.handle(challenge, context())]

    assert ballot["vote"] == "SWITCH" and ballot["chosen_property_id"] == "rival"
    assert response["factors_considered"]["fairness_verdict"] == "unfair"
    assert response["factors_considered"]["findings"][0]["evidence"]["factor"] == "review_confidence"
    assert set(response["evidence_refs"]) == set(refs)


def test_auditor_ignores_challenges_addressed_to_another_agent():
    challenge, _ = audit_case(risk_opinion())
    challenge["payload"]["to_agent"] = "risk"
    evidence = Evidence([])
    agent = AuditorAgent(evidence)

    assert agent.handle(challenge, context()) == []
    assert evidence.calls == []
