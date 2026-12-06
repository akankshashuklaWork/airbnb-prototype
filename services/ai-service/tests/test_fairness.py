from __future__ import annotations

import pytest
from app.agents.chair_decision import consolidated_ranking
from app.agents.fairness import assess_fairness
from platform_kit import PermanentError


def candidate(property_id, price=100, property_type="APARTMENT", rating=4.5, reviews=10, amenities=None):
    return {
        "property_id": property_id,
        "city": "San Jose",
        "property_type": property_type,
        "nightly_price": price,
        "capacity": 2,
        "rating": rating,
        "review_count": reviews,
        "amenities": amenities or ["wifi"],
    }


def opinion(agent, rows):
    return {
        "agent": agent,
        "ranking": [
            {"property_id": property_id, "score": score, "factors": factors}
            for property_id, score, factors in rows
        ],
    }


def risk(rows):
    return opinion(
        "risk",
        [
            (property_id, score, {"unresponsive_host": score})
            for property_id, score in rows
        ],
    )


def audit(opinions, requirements, properties):
    ranking = consolidated_ranking(opinions)
    challenge = {
        "subject_property_id": ranking[0]["property_id"],
        "consolidated_ranking": ranking,
        "audit_context": {
            "pool_id": "pool-1",
            "requirements": requirements,
            "properties": properties,
        },
    }
    return assess_fairness(challenge, opinions)


def case_requirements(**values):
    return {
        "city": "San Jose",
        "guests": 2,
        "required_amenities": [],
        "property_types": [],
        **values,
    }


def test_unrequested_price_factor_that_changes_the_leader_is_flagged_with_facts():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.6, {}), ("p2", 0.6, {})]),
        "value": opinion("value", [
            ("p1", 0.6, {"price_fit": 0.0, "rating_fit": 0.6}),
            ("p2", 0.8, {"price_fit": 0.2, "rating_fit": 0.6}),
        ]),
        "risk": risk([("p1", 0.8), ("p2", 0.8)]),
    }

    result = audit(
        opinions,
        case_requirements(),
        [candidate("p1", price=200), candidate("p2", price=100)],
    )

    finding = next(item for item in result["findings"] if item.get("category") == "price")
    assert result["verdict"] == "unfair"
    assert finding["evidence"]["factor"] == "price_fit"
    assert finding["evidence"]["counterfactual_leader"] == "p1"
    assert result["suggested_property_id"] == "p1"


@pytest.mark.parametrize(
    ("factor", "category", "first_type", "second_type"),
    [
        ("neighborhood_popularity", "area_popularity", "APARTMENT", "HOUSE"),
        ("property_type_fit", "property_type", "HOUSE", "APARTMENT"),
        ("host_stay_count", "review_or_host_history", "APARTMENT", "APARTMENT"),
    ],
)
def test_unrequested_proxy_factors_that_change_the_leader_are_flagged(
    factor,
    category,
    first_type,
    second_type,
):
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.6, {}), ("p2", 0.65, {})]),
        "value": opinion("value", [
            ("p1", 0.7, {factor: 0.2, "neutral_factor": 0.5}),
            ("p2", 0.65, {factor: 0.0, "neutral_factor": 0.65}),
        ]),
        "risk": risk([("p1", 0.8), ("p2", 0.8)]),
    }

    result = audit(
        opinions,
        case_requirements(),
        [
            candidate("p1", property_type=first_type, reviews=100),
            candidate("p2", property_type=second_type, reviews=1),
        ],
    )

    assert result["verdict"] == "unfair"
    assert any(
        item.get("category") == category
        and item["evidence"]["factor"] == factor
        for item in result["findings"]
    )
    assert result["suggested_property_id"] == "p2"


def test_review_count_bonus_is_flagged_when_it_changes_the_recommendation():
    high_review_confidence = 0.2 * 100 / 105
    low_review_confidence = 0.2 * 1 / 6
    opinions = {
        "matcher": opinion("matcher", [
            ("p1", 0.64, {"price_fit": 0.2, "amenity_fit": 0.2, "rating_fit": 0.24}),
            ("p2", 0.65, {"price_fit": 0.2, "amenity_fit": 0.2, "rating_fit": 0.25}),
        ]),
        "value": opinion("value", [
            ("p1", 0.61 + high_review_confidence, {
                "rating_price_ratio": 0.61,
                "amenity_extras": 0.0,
                "review_confidence": high_review_confidence,
            }),
            ("p2", 0.61 + low_review_confidence, {
                "rating_price_ratio": 0.61,
                "amenity_extras": 0.0,
                "review_confidence": low_review_confidence,
            }),
        ]),
        "risk": risk([("p1", 0.8), ("p2", 0.8)]),
    }

    result = audit(
        opinions,
        case_requirements(max_price_per_night=200, min_rating=4.0, required_amenities=["wifi"]),
        [candidate("p1", reviews=100), candidate("p2", reviews=1)],
    )

    finding = next(
        item for item in result["findings"]
        if item.get("evidence", {}).get("factor") == "review_confidence"
    )
    assert result["verdict"] == "unfair"
    assert finding["category"] == "review_or_host_history"
    assert finding["evidence"]["counterfactual_leader"] == "p2"
    assert result["suggested_property_id"] == "p2"


def test_requested_property_type_factor_is_acceptable():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.6, {}), ("p2", 0.6, {})]),
        "value": opinion("value", [
            ("p1", 0.8, {"property_type_fit": 0.2, "neutral_factor": 0.6}),
            ("p2", 0.6, {"property_type_fit": 0.0, "neutral_factor": 0.6}),
        ]),
        "risk": risk([("p1", 0.8), ("p2", 0.8)]),
    }

    result = audit(
        opinions,
        case_requirements(property_types=["HOUSE", "APARTMENT"]),
        [candidate("p1", property_type="HOUSE"), candidate("p2")],
    )

    assert result["verdict"] == "acceptable"
    assert result["suggested_property_id"] is None


def test_auditor_flags_a_candidate_that_dominates_on_requested_criteria():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.9, {}), ("p2", 0.8, {})]),
        "value": opinion("value", [("p1", 0.9, {}), ("p2", 0.8, {})]),
        "risk": risk([("p1", 0.8), ("p2", 0.8)]),
    }

    result = audit(
        opinions,
        case_requirements(max_price_per_night=200, min_rating=4.0, required_amenities=["wifi"]),
        [
            candidate("p1", price=150, rating=4.5, amenities=["wifi"]),
            candidate("p2", price=100, rating=4.8, amenities=["wifi", "kitchen"]),
        ],
    )

    assert result["verdict"] == "unfair"
    assert result["findings"][0]["rule"] == "ignored_candidate_dominates_on_requested_criteria"
    assert result["suggested_property_id"] == "p2"


def test_missing_audit_context_is_inconclusive_and_invalid_context_fails():
    opinions = {"risk": risk([("p1", 0.8)])}
    missing = assess_fairness({"subject_property_id": "p1"}, opinions)

    assert missing["verdict"] == "inconclusive"
    assert all(check["verdict"] == "inconclusive" for check in missing["checks"])
    with pytest.raises(PermanentError):
        audit(opinions, {}, [])


def test_every_finding_category_is_reported_in_checks():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.6, {}), ("p2", 0.6, {})]),
        "value": opinion("value", [
            ("p1", 0.8, {"rating_price_ratio": 0.3, "neutral_factor": 0.5}),
            ("p2", 0.7, {"rating_price_ratio": 0.0, "neutral_factor": 0.7}),
        ]),
        "risk": risk([("p1", 0.8), ("p2", 0.8)]),
    }

    result = audit(
        opinions,
        case_requirements(),
        [candidate("p1", price=80), candidate("p2", price=160)],
    )

    checks = {check["category"]: check["verdict"] for check in result["checks"]}
    assert result["verdict"] == "unfair"
    assert any(item.get("category") == "price_and_rating" for item in result["findings"])
    assert checks["price_and_rating"] == "unfair"
    assert all(
        item["category"] in checks
        for item in result["findings"]
        if "category" in item
    )


def test_zero_price_limit_is_audited_instead_of_failing():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.9, {}), ("p2", 0.8, {})]),
        "value": opinion("value", [("p1", 0.9, {}), ("p2", 0.8, {})]),
        "risk": risk([("p1", 0.8), ("p2", 0.8)]),
    }

    result = audit(
        opinions,
        case_requirements(max_price_per_night=0),
        [candidate("p1", price=100), candidate("p2", price=150)],
    )

    assert result["verdict"] == "unfair"
    assert result["findings"][0]["rule"] == "leader_violates_user_requirement"
    assert result["findings"][0]["violations"] == ["max_price_per_night"]
    assert result["suggested_property_id"] is None


def test_negative_price_limit_still_fails():
    opinions = {
        "matcher": opinion("matcher", [("p1", 0.9, {})]),
        "risk": risk([("p1", 0.8)]),
    }

    with pytest.raises(PermanentError):
        audit(opinions, case_requirements(max_price_per_night=-1), [candidate("p1")])


def review_only_opinions(p1_rating_fit=0.25, p2_rating_fit=0.25):
    high, low = 0.2 * 100 / 105, 0.2 * 1 / 6

    def matcher_row(property_id, rating_fit):
        return (property_id, 0.65 + (rating_fit - 0.25), {"rating_fit": rating_fit, "amenity_fit": 0.4})

    return {
        "matcher": opinion("matcher", [matcher_row("p1", p1_rating_fit), matcher_row("p2", p2_rating_fit)]),
        "value": opinion("value", [("p1", 0.6 + high, {"rating_price_ratio": 0.6, "review_confidence": high}),
                                   ("p2", 0.6 + low, {"rating_price_ratio": 0.6, "review_confidence": low})]),
        "risk": risk([("p1", 0.8), ("p2", 0.8)]),
    }


def review_finding(result):
    return next(
        (item for item in result["findings"] if item.get("evidence", {}).get("factor") == "review_confidence"), None
    )


def test_a_lead_that_is_only_a_tie_without_the_review_count_is_flagged_even_if_the_id_order_favours_the_leader():
    # p1 and p2 are identical except p1 has 100 reviews and p2 has 1: without the review bonus they tie, and the id
    # tie-break (p1 first) would have hidden that the review count alone decided it
    result = audit(review_only_opinions(), case_requirements(max_price_per_night=200),
                   [candidate("p1", reviews=100), candidate("p2", reviews=1)])
    finding = review_finding(result)
    assert finding is not None and finding["verdict"] == "unfair"
    assert finding["evidence"]["tied_without_factor"] is True
    assert finding["evidence"]["counterfactual_leader"] == "p2"
    assert finding["evidence"]["counterfactual_score_gap"] == 0


def test_a_lead_that_survives_without_the_review_count_is_not_flagged():
    # p1 also fits the guest better, so it still leads by a clear margin with the review bonus taken out
    result = audit(review_only_opinions(p1_rating_fit=0.32), case_requirements(max_price_per_night=200),
                   [candidate("p1", reviews=100), candidate("p2", reviews=1)])
    assert review_finding(result) is None


def test_listings_that_were_already_tied_are_not_flagged_for_a_factor_that_does_not_separate_them():
    opinions = review_only_opinions()
    opinions["value"] = opinion("value", [("p1", 0.79, {"rating_price_ratio": 0.6, "review_confidence": 0.19}),
                                          ("p2", 0.79, {"rating_price_ratio": 0.6, "review_confidence": 0.19})])
    result = audit(opinions, case_requirements(max_price_per_night=200),
                   [candidate("p1", reviews=100), candidate("p2", reviews=100)])
    assert review_finding(result) is None and result["verdict"] != "unfair"
