from __future__ import annotations

import re
from math import isfinite
from typing import Any

from platform_kit import PermanentError

from .chair_decision import consolidated_ranking

TIE_TOLERANCE = 1e-5  # the average and each factor are rounded to six places: a gap this small is rounding, a tie

SAFE_RISK_FACTORS = frozenset({
    "repeated_host_cancellations",
    "cleanliness_complaints",
    "missing_requested_amenities",
    "unresponsive_host",
})


def candidate_meets_request(challenge: dict[str, Any], property_id: str) -> bool:
    context = challenge.get("audit_context")
    if not isinstance(context, dict):
        return False
    requirements = _validated_requirements(context.get("requirements"))
    properties = _validated_properties(context.get("properties"))
    facts = properties.get(property_id)
    return facts is not None and not _violations(facts, requirements)


def assess_fairness(
    challenge: dict[str, Any],
    opinions: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    context = challenge.get("audit_context")
    if not isinstance(context, dict):
        return _inconclusive("missing_audit_context", "The challenge does not include request and candidate evidence.")
    requirements = _validated_requirements(context.get("requirements"))
    properties = _validated_properties(context.get("properties"))
    scores = _validated_consolidated_ranking(challenge, opinions)
    if not scores:
        return _inconclusive("missing_consolidated_ranking", "No consolidated ranking is available to audit.")
    leader = challenge.get("subject_property_id")
    if not isinstance(leader, str) or leader not in scores or leader not in properties:
        raise PermanentError("fairness challenge leader is not in the stored candidate evidence")
    baseline_winner = min(scores, key=lambda property_id: (-scores[property_id], property_id))
    if leader != baseline_winner:
        raise PermanentError("fairness challenge leader does not match the consolidated ranking")
    risk_scores = _risk_scores(opinions.get("risk"))
    findings: list[dict[str, Any]] = []
    suggested: set[str] = set()
    leader_violations = _violations(properties[leader], requirements)
    if leader_violations:
        alternatives = _eligible_alternatives(scores, properties, requirements, risk_scores, leader)
        candidate = alternatives[0] if alternatives else None
        finding = {
            "rule": "leader_violates_user_requirement",
            "verdict": "unfair",
            "property_id": leader,
            "violations": leader_violations,
            "evidence": _facts(properties[leader], leader_violations),
        }
        if candidate is not None:
            finding["suggested_property_id"] = candidate
            suggested.add(candidate)
        findings.append(finding)
    else:
        dominated = _dominating_alternatives(
            leader, scores, properties, requirements, risk_scores
        )
        if dominated:
            candidate = dominated[0]
            findings.append({
                "rule": "ignored_candidate_dominates_on_requested_criteria",
                "verdict": "unfair",
                "property_id": candidate,
                "leader": leader,
                "evidence": _comparison_facts(
                    properties[leader],
                    properties[candidate],
                    requirements,
                    risk_scores.get(leader),
                    risk_scores.get(candidate),
                ),
            })
            suggested.add(candidate)
    factor_findings, factor_suggestions = _unrequested_factor_findings(
        opinions, scores, requirements, properties, risk_scores, leader
    )
    findings.extend(factor_findings)
    suggested.update(factor_suggestions)
    verdicts = {finding["verdict"] for finding in findings}
    verdict = "unfair" if "unfair" in verdicts else "inconclusive" if "inconclusive" in verdicts else "acceptable"
    chosen_suggestion = next(
        (
            property_id
            for property_id in sorted(suggested, key=lambda item: (-scores[item], item))
            if property_id != leader
            and property_id in properties
            and not _violations(properties[property_id], requirements)
            and risk_scores.get(property_id) is not None
            and risk_scores[property_id] >= 0.5
        ),
        None,
    )
    return {
        "verdict": verdict,
        "findings": findings,
        "suggested_property_id": chosen_suggestion,
        "checks": _category_checks(findings),
    }


def _validated_properties(value: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(value, list):
        raise PermanentError("fairness audit context has no candidate list")
    properties = {}
    for item in value:
        if not isinstance(item, dict):
            raise PermanentError("fairness audit candidate must be an object")
        property_id = item.get("property_id")
        city, property_type = item.get("city"), item.get("property_type")
        price, capacity = item.get("nightly_price"), item.get("capacity")
        rating, review_count = item.get("rating"), item.get("review_count")
        amenities = item.get("amenities")
        if (
            not isinstance(property_id, str)
            or not property_id
            or property_id in properties
            or not isinstance(city, str)
            or not city.strip()
            or not isinstance(property_type, str)
            or not property_type.strip()
            or not _finite_number(price, 0)
            or not isinstance(capacity, int)
            or isinstance(capacity, bool)
            or capacity < 1
            or not _finite_number(rating, 0, 5)
            or not isinstance(review_count, int)
            or isinstance(review_count, bool)
            or review_count < 0
            or not isinstance(amenities, list)
            or any(not isinstance(amenity, str) or not amenity for amenity in amenities)
        ):
            raise PermanentError(f"fairness audit candidate {property_id!r} has invalid facts")
        properties[property_id] = {
            **item,
            "nightly_price": float(price),
            "rating": float(rating),
            "amenities": set(amenities),
        }
    return properties


def _validated_requirements(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise PermanentError("fairness audit context has no requirements object")
    city = value.get("city")
    guests = value.get("guests")
    budget = value.get("max_price_per_night")
    minimum_rating = value.get("min_rating")
    property_types = value.get("property_types", [])
    amenities = value.get("required_amenities", [])
    if city is not None and (not isinstance(city, str) or not city.strip()):
        raise PermanentError("fairness audit request has an invalid city")
    if guests is not None and (
        not isinstance(guests, int) or isinstance(guests, bool) or guests < 1
    ):
        raise PermanentError("fairness audit request has an invalid guest count")
    if budget is not None and not _finite_number(budget, 0):
        raise PermanentError("fairness audit request has an invalid price limit")
    if minimum_rating is not None and not _finite_number(minimum_rating, 0, 5):
        raise PermanentError("fairness audit request has an invalid minimum rating")
    if not isinstance(property_types, list) or any(
        not isinstance(item, str) or not item.strip() for item in property_types
    ):
        raise PermanentError("fairness audit request has invalid property types")
    if not isinstance(amenities, list) or any(
        not isinstance(item, str) or not item.strip() for item in amenities
    ):
        raise PermanentError("fairness audit request has invalid amenities")
    return value


def _validated_consolidated_ranking(
    challenge: dict[str, Any],
    opinions: dict[str, dict[str, Any]],
) -> dict[str, float]:
    actual = challenge.get("consolidated_ranking")
    if not isinstance(actual, list):
        raise PermanentError("fairness challenge has no consolidated ranking")
    scores = {}
    for row in actual:
        if not isinstance(row, dict):
            raise PermanentError("fairness consolidated ranking contains an invalid row")
        property_id, score = row.get("property_id"), row.get("avg_score")
        if (
            not isinstance(property_id, str)
            or not property_id
            or property_id in scores
            or not _finite_number(score, 0, 1)
        ):
            raise PermanentError("fairness consolidated ranking contains invalid scores")
        scores[property_id] = float(score)
    expected = consolidated_ranking(opinions)
    if scores != {row["property_id"]: row["avg_score"] for row in expected}:
        raise PermanentError("fairness challenge ranking does not match stored opinions")
    return scores


def _risk_scores(opinion: dict[str, Any] | None) -> dict[str, float]:
    if opinion is None:
        return {}
    ranking = opinion.get("ranking")
    if not isinstance(ranking, list):
        raise PermanentError("risk opinion has no ranking")
    scores = {}
    for row in ranking:
        if not isinstance(row, dict):
            raise PermanentError("risk opinion contains an invalid row")
        property_id, score = row.get("property_id"), row.get("score")
        if (
            not isinstance(property_id, str)
            or not property_id
            or property_id in scores
            or not _finite_number(score, 0, 1)
        ):
            raise PermanentError("risk opinion contains invalid safety evidence")
        scores[property_id] = float(score)
    return scores


def _violations(property_facts: dict[str, Any], requirements: dict[str, Any]) -> list[str]:
    violations = []
    city = requirements.get("city")
    if isinstance(city, str) and city.strip() and city.casefold() != property_facts["city"].casefold():
        violations.append("city")
    guests = requirements.get("guests")
    if isinstance(guests, int) and not isinstance(guests, bool) and property_facts["capacity"] < guests:
        violations.append("capacity")
    max_price = requirements.get("max_price_per_night")
    if max_price is not None and _finite_number(max_price, 0) and property_facts["nightly_price"] > max_price:
        violations.append("max_price_per_night")
    min_rating = requirements.get("min_rating")
    if min_rating is not None and _finite_number(min_rating, 0, 5) and property_facts["rating"] < min_rating:
        violations.append("min_rating")
    property_types = requirements.get("property_types", [])
    if isinstance(property_types, list) and property_types:
        allowed = {item.casefold() for item in property_types if isinstance(item, str)}
        if allowed and property_facts["property_type"].casefold() not in allowed:
            violations.append("property_types")
    required_amenities = requirements.get("required_amenities", [])
    if isinstance(required_amenities, list):
        required = {item.casefold() for item in required_amenities if isinstance(item, str)}
        if not required.issubset({item.casefold() for item in property_facts["amenities"]}):
            violations.append("required_amenities")
    return violations


def _eligible_alternatives(
    scores: dict[str, float],
    properties: dict[str, dict[str, Any]],
    requirements: dict[str, Any],
    risk_scores: dict[str, float],
    leader: str,
) -> list[str]:
    return sorted(
        (
            property_id for property_id in scores
            if property_id != leader
            and property_id in properties
            and not _violations(properties[property_id], requirements)
            and risk_scores.get(property_id) is not None
            and risk_scores[property_id] >= 0.5
        ),
        key=lambda property_id: (-scores[property_id], property_id),
    )


def _dominating_alternatives(
    leader: str,
    scores: dict[str, float],
    properties: dict[str, dict[str, Any]],
    requirements: dict[str, Any],
    risk_scores: dict[str, float],
) -> list[str]:
    leader_facts = properties[leader]
    leader_safety = risk_scores.get(leader)
    if leader_safety is None:
        return []
    budget = requirements.get("max_price_per_night")
    min_rating = requirements.get("min_rating")
    required = requirements.get("required_amenities", [])
    has_requested_dimensions = (
        budget is not None
        or min_rating is not None
        or isinstance(required, list) and bool(required)
    )
    if not has_requested_dimensions:
        return []
    candidates = []
    for property_id, facts in properties.items():
        if (
            property_id == leader
            or property_id not in scores
            or _violations(facts, requirements)
            or risk_scores.get(property_id) is None
            or risk_scores[property_id] < leader_safety
        ):
            continue
        no_worse = True
        strictly_better = False
        if budget is not None:
            no_worse &= facts["nightly_price"] <= leader_facts["nightly_price"]
            strictly_better |= facts["nightly_price"] < leader_facts["nightly_price"]
        if min_rating is not None:
            no_worse &= facts["rating"] >= leader_facts["rating"]
            strictly_better |= facts["rating"] > leader_facts["rating"]
        if isinstance(required, list) and required:
            leader_amenities = {item.casefold() for item in leader_facts["amenities"]}
            candidate_amenities = {item.casefold() for item in facts["amenities"]}
            no_worse &= leader_amenities.issubset(candidate_amenities)
            strictly_better |= candidate_amenities > leader_amenities
        if no_worse and strictly_better:
            candidates.append(property_id)
    return sorted(candidates, key=lambda property_id: (-scores[property_id], property_id))


def _unrequested_factor_findings(
    opinions: dict[str, dict[str, Any]],
    scores: dict[str, float],
    requirements: dict[str, Any],
    properties: dict[str, dict[str, Any]],
    risk_scores: dict[str, float],
    leader: str,
) -> tuple[list[dict[str, Any]], set[str]]:
    if not opinions:
        return [], set()
    factor_totals: dict[str, dict[str, float]] = {}
    factor_agents: dict[str, set[str]] = {}
    for agent, opinion in opinions.items():
        ranking = opinion.get("ranking")
        if not isinstance(ranking, list):
            raise PermanentError(f"{agent} opinion has no ranking")
        for row in ranking:
            if not isinstance(row, dict) or not isinstance(row.get("property_id"), str):
                raise PermanentError(f"{agent} opinion contains invalid fairness ranking data")
            property_id = row["property_id"]
            factors = row.get("factors")
            if not isinstance(factors, dict):
                raise PermanentError(f"{agent} opinion has no score factors")
            for name, value in factors.items():
                if not isinstance(name, str) or not _finite_number(value, 0, 1):
                    raise PermanentError(f"{agent} opinion contains an invalid score factor")
                factor_totals.setdefault(name, {}).setdefault(property_id, 0.0)
                factor_totals[name][property_id] += float(value)
                factor_agents.setdefault(name, set()).add(agent)
    findings = []
    suggestions = set()
    denominator = len(opinions)
    baseline_winner = min(scores, key=lambda property_id: (-scores[property_id], property_id))
    for name in sorted(factor_totals):
        policy = _factor_policy(name, requirements)
        if policy == "allowed":
            continue
        adjusted = {
            property_id: score - factor_totals[name].get(property_id, 0.0) / denominator
            for property_id, score in scores.items()
        }
        adjusted_winner = min(adjusted, key=lambda property_id: (-adjusted[property_id], property_id))
        # Without the factor the leader may only be tied with the best rival. Then the factor is what put it ahead and the
        # order after removal is just the id tie-break, so the rival is named as the counterfactual leader, not the leader.
        rivals = [property_id for property_id in adjusted if property_id != baseline_winner]
        best_rival = min(rivals, key=lambda property_id: (-adjusted[property_id], property_id)) if rivals else None
        # (listings that were already tied before the factor was taken out are not put ahead by it)
        tied_without = (
            best_rival is not None
            and scores[baseline_winner] - scores[best_rival] > TIE_TOLERANCE
            and adjusted[baseline_winner] - adjusted[best_rival] <= TIE_TOLERANCE
        )
        if adjusted_winner == baseline_winner and not tied_without:
            continue
        if adjusted_winner == baseline_winner:
            adjusted_winner = best_rival
        category, verdict = policy
        evidence = {
            "factor": name,
            "agents": sorted(factor_agents[name]),
            "original_leader": baseline_winner,
            "counterfactual_leader": adjusted_winner,
            "tied_without_factor": tied_without,
            "original_score_gap": round(scores[baseline_winner] - scores[adjusted_winner], 6),
            "counterfactual_score_gap": round(
                adjusted[baseline_winner] - adjusted[adjusted_winner], 6
            ),
        }
        if baseline_winner in properties and adjusted_winner in properties:
            evidence["candidate_facts"] = [
                _factor_fact(properties[baseline_winner], name),
                _factor_fact(properties[adjusted_winner], name),
            ]
        finding = {
            "rule": "unrequested_factor_changes_recommendation" if verdict == "unfair"
            else "unverified_factor_changes_recommendation",
            "verdict": verdict,
            "category": category,
            "evidence": evidence,
        }
        if (
            verdict == "unfair"
            and adjusted_winner != leader
            and adjusted_winner in properties
            and not _violations(properties[adjusted_winner], requirements)
            and risk_scores.get(adjusted_winner) is not None
            and risk_scores[adjusted_winner] >= 0.5
        ):
            finding["suggested_property_id"] = adjusted_winner
            suggestions.add(adjusted_winner)
        findings.append(finding)
    return findings, suggestions


def _factor_policy(name: str, requirements: dict[str, Any]) -> str | tuple[str, str]:
    normalized = re.sub(r"[^a-z0-9]+", "_", name.casefold()).strip("_")
    if normalized in SAFE_RISK_FACTORS:
        return "allowed"
    if normalized == "rating_price_ratio":
        has_budget = requirements.get("max_price_per_night") is not None
        has_rating = requirements.get("min_rating") is not None
        if has_budget and has_rating:
            return "allowed"
        if not has_budget and not has_rating:
            return "price_and_rating", "unfair"
        return "price_and_rating", "inconclusive"
    if "popularity" in normalized or "popular" in normalized or "neighborhood" in normalized or "area_" in normalized:
        return "area_popularity", "unfair"
    if "review" in normalized or "host_history" in normalized or "stay_count" in normalized:
        return "review_or_host_history", "unfair"
    if "property_type" in normalized or "propertytype" in normalized:
        if requirements.get("property_types"):
            return "allowed"
        return "property_type", "unfair"
    if "price" in normalized:
        if requirements.get("max_price_per_night") is not None:
            return "allowed"
        return "price", "unfair"
    if "amenity" in normalized:
        if normalized == "amenity_fit" and requirements.get("required_amenities"):
            return "allowed"
        if normalized == "amenity_extras":
            return "extra_amenities", "unfair"
        return "amenities", "unfair"
    if "rating" in normalized:
        if requirements.get("min_rating") is not None:
            return "allowed"
        return "rating", "unfair"
    return "unrecognized_factor", "inconclusive"


def _category_checks(
    findings: list[dict[str, Any]],
    context_missing: bool = False,
) -> list[dict[str, str]]:
    categories = (
        "price",
        "price_and_rating",
        "rating",
        "amenities",
        "extra_amenities",
        "area_popularity",
        "review_or_host_history",
        "property_type",
        "ignored_candidate",
        "unrecognized_factor",
    )
    verdicts = {
        category: [
            item["verdict"] for item in findings
            if item.get("category") == category
            or category == "ignored_candidate"
            and item.get("rule") in {
                "leader_violates_user_requirement",
                "ignored_candidate_dominates_on_requested_criteria",
            }
        ]
        for category in categories
    }
    return [
        {
            "category": category,
            "verdict": (
                "inconclusive" if context_missing
                else "unfair" if "unfair" in verdicts[category]
                else "inconclusive" if "inconclusive" in verdicts[category]
                else "acceptable"
            ),
        }
        for category in categories
    ]


def _facts(property_facts: dict[str, Any], dimensions: list[str]) -> dict[str, Any]:
    values = {
        dimension: property_facts.get({
            "max_price_per_night": "nightly_price",
            "min_rating": "rating",
            "required_amenities": "amenities",
            "property_types": "property_type",
            "city": "city",
            "capacity": "capacity",
        }[dimension])
        for dimension in dimensions
    }
    return {
        "property_id": property_facts["property_id"],
        "values": {
            key: sorted(value) if isinstance(value, set) else value
            for key, value in values.items()
        },
    }


def _comparison_facts(
    leader: dict[str, Any],
    alternative: dict[str, Any],
    requirements: dict[str, Any],
    leader_safety: float | None,
    alternative_safety: float | None,
) -> dict[str, Any]:
    dimensions = []
    if requirements.get("max_price_per_night") is not None:
        dimensions.append("max_price_per_night")
    if requirements.get("min_rating") is not None:
        dimensions.append("min_rating")
    if requirements.get("required_amenities"):
        dimensions.append("required_amenities")
    return {
        "leader": _facts(leader, dimensions),
        "alternative": _facts(alternative, dimensions),
        "risk_scores": {
            "leader": leader_safety,
            "alternative": alternative_safety,
        },
    }


def _factor_fact(property_facts: dict[str, Any], factor: str) -> dict[str, Any]:
    normalized = factor.casefold()
    fact_fields = {
        "price": ("nightly_price",),
        "review": ("review_count",),
        "property_type": ("property_type",),
        "amenity": ("amenities",),
    }
    selected = next(
        (fields for marker, fields in fact_fields.items() if marker in normalized),
        (),
    )
    return {
        "property_id": property_facts["property_id"],
        "values": {
            key: sorted(property_facts[key]) if isinstance(property_facts[key], set) else property_facts[key]
            for key in selected
        },
    }


def _inconclusive(rule: str, reason: str) -> dict[str, Any]:
    findings = [{"rule": rule, "verdict": "inconclusive", "evidence": reason}]
    return {
        "verdict": "inconclusive",
        "findings": findings,
        "suggested_property_id": None,
        "checks": _category_checks(findings, context_missing=True),
    }


def _finite_number(value: Any, minimum: float, maximum: float | None = None) -> bool:
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and isfinite(float(value))
        and value >= minimum
        and (maximum is None or value <= maximum)
    )
