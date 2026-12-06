from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from app.agents.chair_decision import (
    build_challenges,
    compute_disagreement,
    consolidated_ranking,
    final_decision,
    make_decision,
)
from platform_kit import PermanentError


def opinion(agent, scores, confidence=0.8, flags=None):
    ranking = [
        {
            "property_id": property_id,
            "score": score,
            "factors": {"score": score},
            "flags": (flags or {}).get(property_id, []),
        }
        for property_id, score in scores
    ]
    return {
        "agent": agent,
        "confidence": confidence,
        "top1": ranking[0]["property_id"],
        "ranking": ranking,
    }


def three_opinions():
    return {
        "matcher": opinion("matcher", [("p1", 0.9), ("p2", 0.88), ("p3", 0.6)]),
        "value": opinion("value", [("p1", 0.9), ("p2", 0.88), ("p3", 0.6)]),
        "risk": opinion("risk", [("p1", 0.9), ("p2", 0.92), ("p3", 0.3)]),
    }


def audit_context(opinions, requirements=None):
    property_ids = sorted({
        row["property_id"]
        for item in opinions.values()
        for row in item["ranking"]
    })
    return {
        "pool_id": "pool-1",
        "requirements": requirements or {},
        "properties": [
            {
                "property_id": property_id,
                "city": "San Jose",
                "property_type": "APARTMENT",
                "nightly_price": 100.0,
                "capacity": 2,
                "rating": 4.5,
                "review_count": 10,
                "amenities": [],
            }
            for property_id in property_ids
        ],
    }


def test_disagreement_is_one_minus_mean_pairwise_top_three_jaccard():
    identical = {
        "matcher": opinion("matcher", [("p1", 0.9), ("p2", 0.8), ("p3", 0.7)]),
        "risk": opinion("risk", [("p1", 0.8), ("p2", 0.7), ("p3", 0.6)]),
    }
    disjoint = {
        "matcher": opinion("matcher", [("p1", 0.9), ("p2", 0.8), ("p3", 0.7)]),
        "risk": opinion("risk", [("p4", 0.9), ("p5", 0.8), ("p6", 0.7)]),
    }
    partial = {
        "matcher": opinion("matcher", [("p1", 0.9), ("p2", 0.8), ("p3", 0.7)]),
        "risk": opinion("risk", [("p1", 0.9), ("p2", 0.8), ("p4", 0.7)]),
    }

    assert compute_disagreement(identical) == 0
    assert compute_disagreement(disjoint) == 1
    assert compute_disagreement(partial) == 0.5


def test_consolidated_ranking_averages_available_scores_and_sorts_ties_by_id():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.8), ("p2", 0.7)]),
        "risk": opinion("risk", [("p2", 0.9), ("p1", 0.6)]),
        "value": opinion("value", [("p2", 0.8), ("p1", 0.7)]),
    }

    assert consolidated_ranking(opinions) == [
        {"property_id": "p2", "avg_score": 0.8},
        {"property_id": "p1", "avg_score": 0.7},
    ]


def test_unranked_candidates_contribute_zero_to_the_consolidated_average():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.9), ("p2", 0.5)]),
        "risk": opinion("risk", [("p2", 0.5)]),
    }

    assert consolidated_ranking(opinions) == [
        {"property_id": "p2", "avg_score": 0.5},
        {"property_id": "p1", "avg_score": 0.45},
    ]


def test_challenges_are_stable_addressed_and_include_the_evidence_refs():
    opinions = three_opinions()
    refs = {agent: f"message-{agent}" for agent in opinions}
    now = datetime(2026, 12, 1, tzinfo=UTC)

    context = audit_context(opinions)
    first = build_challenges("task-1", opinions, refs, now, context)
    second = build_challenges("task-1", opinions, refs, now + timedelta(seconds=1), context)
    challenges = {challenge["to_agent"]: challenge for challenge in first}

    assert set(challenges) == {"matcher", "risk", "value", "auditor"}
    assert challenges["matcher"]["subject_property_id"] == "p1"
    assert challenges["matcher"]["rival_property_id"] == "p2"
    assert challenges["risk"]["rival_property_id"] == "p2"
    assert challenges["auditor"]["kind"] == "AUDIT"
    assert challenges["matcher"]["evidence_refs"] == [
        "message-matcher",
        "message-risk",
        "message-value",
    ]
    assert challenges["matcher"]["challenge_id"] == second[0]["challenge_id"]
    assert challenges["matcher"]["respond_by"].endswith("Z")


def test_one_candidate_challenges_omit_a_missing_rival():
    opinions = {"matcher": opinion("matcher", [("p1", 0.9)])}

    challenges = build_challenges(
        "task-1",
        opinions,
        {"matcher": "message-1"},
        datetime.now(UTC),
        audit_context(opinions),
    )

    assert len(challenges) == 2
    assert all("rival_property_id" not in challenge for challenge in challenges)


def test_majority_vote_wins_and_the_tally_keeps_abstentions():
    opinions = three_opinions()
    votes = {
        "matcher": {"vote": "KEEP", "chosen_property_id": "p1", "reason": "Supported"},
        "risk": {"vote": "KEEP", "chosen_property_id": "p1", "reason": "Safe"},
        "value": {"vote": "SWITCH", "chosen_property_id": "p2", "reason": "Better value"},
        "auditor": {"vote": "ABSTAIN", "chosen_property_id": None, "reason": "Insufficient evidence"},
    }

    result = make_decision(opinions, votes, {"p1": 100, "p2": 120, "p3": 80}, {"p1", "p2", "p3"}, [])

    assert result["outcome"] == "CONSENSUS"
    assert result["recommended_property_id"] == "p1"
    assert result["vote_tally"] == {
        "KEEP": 2,
        "SWITCH": 1,
        "ABSTAIN": 1,
        "by_property": {"p1": 2, "p2": 1},
    }
    assert result["confidence"] > 0


def test_written_rule_prefers_the_safest_candidate_within_the_top_score_window():
    result = make_decision(
        three_opinions(),
        {},
        {"p1": 100, "p2": 140, "p3": 70},
        {"p1", "p2", "p3"},
        [],
    )

    assert result["outcome"] == "RESOLVED_BY_RULE"
    assert result["recommended_property_id"] == "p2"
    assert "within 0.05" in result["decision_rule_applied"]
    assert result["runner_up_property_id"] == "p1"


def test_written_rule_excludes_safety_below_threshold():
    opinions = {
        "matcher": opinion("matcher", [("p1", 1.0), ("p2", 0.8)]),
        "value": opinion("value", [("p1", 1.0), ("p2", 0.8)]),
        "risk": opinion("risk", [("p2", 0.8), ("p1", 0.49)]),
    }

    result = make_decision(opinions, {}, {"p1": 80, "p2": 120}, {"p1", "p2"}, [])

    assert result["recommended_property_id"] == "p2"
    assert result["outcome"] == "RESOLVED_BY_RULE"


def test_unavailable_majority_falls_back_to_the_written_rule():
    opinions = three_opinions()
    votes = {
        "matcher": {"vote": "KEEP", "chosen_property_id": "p1", "reason": "Supported"},
        "risk": {"vote": "KEEP", "chosen_property_id": "p1", "reason": "Supported"},
        "value": {"vote": "SWITCH", "chosen_property_id": "p1", "reason": "Supported"},
    }

    result = make_decision(opinions, votes, {"p1": 100, "p2": 120, "p3": 80}, {"p2"}, [])

    assert result["outcome"] == "RESOLVED_BY_RULE"
    assert result["recommended_property_id"] == "p2"


def test_equal_safety_and_price_use_a_stable_deadlock_tiebreak():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.9), ("p2", 0.9)]),
        "value": opinion("value", [("p1", 0.9), ("p2", 0.9)]),
        "risk": opinion("risk", [("p1", 0.8), ("p2", 0.8)]),
    }

    result = make_decision(opinions, {}, {"p1": 100, "p2": 100}, {"p1", "p2"}, [])

    assert result["outcome"] == "DEADLOCK_FORCED"
    assert result["recommended_property_id"] == "p1"


def test_missing_risk_agent_recommends_without_assuming_safety():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.9), ("p2", 0.88)]),
        "value": opinion("value", [("p1", 0.9), ("p2", 0.88)]),
    }

    result = final_decision(opinions, {}, {"p1": 120, "p2": 100}, {"p1", "p2"}, set(), set(), True)

    assert result["outcome"] == "PARTIAL"
    assert result["recommended_property_id"] == "p2"
    assert result["runner_up_property_id"] == "p1"
    assert result["missing_agents"] == ["risk"]
    assert result["risks"] == []
    assert result["decision_rule_applied"] == (
        "The risk agent did not respond, so the written rule shortlisted candidates within 0.05 of the top score "
        "and selected the lowest price without a safety check."
    )
    assert result["limitations"] == [
        "No response or vote was received from risk.",
        "Safety was not assessed because the risk agent did not respond; "
        "check the host and the listing before booking.",
        "The recommendation is partial because these agents were missing: risk.",
    ]
    assert 0 < result["confidence"] < 1


def test_missing_risk_agent_breaks_a_price_tie_by_property_id():
    opinions = {
        "matcher": opinion("matcher", [("p2", 0.9), ("p1", 0.9)]),
        "value": opinion("value", [("p2", 0.9), ("p1", 0.9)]),
    }

    result = final_decision(opinions, {}, {"p1": 100, "p2": 100}, {"p1", "p2"}, set(), set(), True)

    assert result["recommended_property_id"] == "p1"
    assert result["runner_up_property_id"] == "p2"
    assert result["outcome"] == "DEADLOCK_FORCED"
    assert result["missing_agents"] == ["risk"]
    assert "tied on price without a safety check" in result["decision_rule_applied"]
    assert "The recommendation is partial because these agents were missing: risk." in result["limitations"]


def test_all_agents_present_tie_is_stored_as_deadlock_forced():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.9), ("p2", 0.9)]),
        "value": opinion("value", [("p1", 0.9), ("p2", 0.9)]),
        "risk": opinion("risk", [("p1", 0.8), ("p2", 0.8)]),
    }
    votes = {
        "matcher": {"vote": "KEEP", "chosen_property_id": "p1", "reason": "Supported"},
        "value": {"vote": "SWITCH", "chosen_property_id": "p2", "reason": "Supported"},
        "risk": {"vote": "ABSTAIN", "chosen_property_id": None, "reason": "Tied"},
        "auditor": {"vote": "ABSTAIN", "chosen_property_id": None, "reason": "Tied"},
    }
    voters = set(votes)

    result = final_decision(opinions, votes, {"p1": 100, "p2": 100}, {"p1", "p2"}, voters, voters, True)

    assert result["outcome"] == "DEADLOCK_FORCED"
    assert result["missing_agents"] == []
    assert result["recommended_property_id"] == "p1"
    assert result["runner_up_property_id"] == "p2"
    assert {row["agent"] for row in result["dissent"]} == {"value", "risk", "auditor"}


def test_missing_agent_without_a_tie_is_still_partial():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.9), ("p2", 0.88)]),
        "value": opinion("value", [("p1", 0.9), ("p2", 0.88)]),
    }

    result = final_decision(opinions, {}, {"p1": 100, "p2": 120}, {"p1", "p2"}, set(), set(), True)

    assert result["outcome"] == "PARTIAL"
    assert result["recommended_property_id"] == "p1"


def test_risk_agent_present_still_excludes_properties_without_safety_evidence():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.9), ("p2", 0.9)]),
        "value": opinion("value", [("p1", 0.9), ("p2", 0.9)]),
        "risk": opinion("risk", [("p2", 0.3)]),
    }

    result = make_decision(opinions, {}, {"p1": 100, "p2": 100}, {"p1", "p2"}, [])

    assert result["outcome"] == "NO_MATCH"
    assert result["recommended_property_id"] is None
    assert "No shortlisted candidate had documented safety of at least 0.5." in result["limitations"]
    assert not any("risk agent did not respond" in item for item in result["limitations"])


def test_empty_pool_returns_a_valid_no_match_result():
    result = make_decision({}, {}, {}, set(), [])

    assert result["outcome"] == "NO_MATCH"
    assert result["recommended_property_id"] is None
    assert result["decision_rule_applied"]
    assert result["vote_tally"]["ABSTAIN"] == 0


def test_unknown_availability_and_malformed_vote_are_rejected():
    with pytest.raises(PermanentError):
        make_decision(three_opinions(), {}, {"p1": 100}, {"unknown"}, [])
    with pytest.raises(PermanentError):
        make_decision(
            three_opinions(),
            {"matcher": {"vote": "KEEP", "chosen_property_id": "unknown"}},
            {"p1": 100, "p2": 100, "p3": 100},
            {"p1", "p2", "p3"},
            [],
        )


def test_duplicate_candidates_in_an_opinion_are_rejected():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.9), ("p1", 0.8)]),
    }

    with pytest.raises(PermanentError):
        consolidated_ranking(opinions)
