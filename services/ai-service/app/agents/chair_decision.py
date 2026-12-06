from __future__ import annotations

import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from math import isfinite
from typing import Any

from platform_kit import PermanentError

from .chair_store import ANALYSIS_AGENTS, VOTING_AGENTS

NEAR_TOP_SCORE_GAP = 0.05
MINIMUM_SAFETY_SCORE = 0.5


def compute_disagreement(opinions: dict[str, dict[str, Any]]) -> float:
    top_threes = []
    for agent, opinion in sorted(opinions.items()):
        top_threes.append({row["property_id"] for row in _validated_ranking(opinion, agent)[:3]})
    if len(top_threes) < 2:
        return 0.0
    pairwise = []
    for index, first in enumerate(top_threes):
        for second in top_threes[index + 1:]:
            union = first | second
            pairwise.append(len(first & second) / len(union) if union else 1.0)
    return round(1 - sum(pairwise) / len(pairwise), 6)


def consolidated_ranking(opinions: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    scores: dict[str, list[float]] = {}
    denominator = len(opinions)
    for agent, opinion in sorted(opinions.items()):
        for row in _validated_ranking(opinion, agent):
            scores.setdefault(row["property_id"], []).append(float(row["score"]))
    return [
        {"property_id": property_id, "avg_score": round(sum(values) / denominator, 6)}
        for property_id, values in sorted(
            scores.items(),
            key=lambda item: (-sum(item[1]) / denominator, item[0]),
        )
    ]


def build_challenges(
    task_id: str,
    opinions: dict[str, dict[str, Any]],
    opinion_refs: dict[str, str],
    now: datetime,
    audit_context: dict[str, Any],
) -> list[dict[str, Any]]:
    if not task_id or not opinions:
        raise PermanentError("challenges require a task and at least one round-zero opinion")
    if set(opinion_refs) != set(opinions) or any(
        not isinstance(ref, str) or not ref for ref in opinion_refs.values()
    ):
        raise PermanentError("challenge evidence references do not match the round-zero opinions")
    if now.tzinfo is None:
        raise PermanentError("challenge time must include a timezone")
    if not isinstance(audit_context, dict):
        raise PermanentError("challenges require an audit context")
    ranking = consolidated_ranking(opinions)
    if not ranking:
        raise PermanentError("consolidated ranking is empty")
    leader = ranking[0]["property_id"]
    strongest_alternative = next(
        (row["property_id"] for row in ranking[1:] if row["property_id"] != leader),
        None,
    )
    disagreement = {
        "score": compute_disagreement(opinions),
        "consolidated_leader": leader,
        "top1_by_agent": {
            agent: _validated_ranking(opinion, agent)[0]["property_id"]
            for agent, opinion in sorted(opinions.items())
        },
    }
    evidence_refs = [opinion_refs[agent] for agent in sorted(opinions)]
    respond_by = (now.astimezone(UTC) + timedelta(seconds=10)).isoformat(
        timespec="milliseconds"
    ).replace("+00:00", "Z")
    targets = sorted(opinions) + ["auditor"]
    challenges = []
    for agent in targets:
        opinion = opinions.get(agent)
        agent_top1 = opinion["ranking"][0]["property_id"] if opinion else leader
        rival = (
            agent_top1
            if agent in ANALYSIS_AGENTS and agent_top1 != leader
            else strongest_alternative
        )
        challenge_id = f"challenge-{uuid.uuid5(uuid.NAMESPACE_URL, f'{task_id}:{agent}').hex}"
        if agent == "auditor":
            question = (
                "Audit the leader and its strongest available alternative for unsupported risk penalties "
                "and safer near-tied options."
            )
            kind = "AUDIT"
        elif agent_top1 != leader:
            question = (
                f"Explain why your top choice {agent_top1} differs from the consolidated leader {leader}, "
                "using only the cited pool evidence."
            )
            kind = "DISAGREEMENT"
        else:
            question = (
                f"Defend the consolidated leader {leader} against the strongest available alternative "
                f"{rival or 'when no alternative exists'}, using only the cited pool evidence."
            )
            kind = "DISAGREEMENT"
        challenge = {
            "task_id": task_id,
            "round": 1,
            "challenge_id": challenge_id,
            "to_agent": agent,
            "kind": kind,
            "disagreement": disagreement,
            "question": question,
            "subject_property_id": leader,
            "consolidated_ranking": ranking,
            "evidence_refs": evidence_refs,
            "respond_by": respond_by,
        }
        if agent == "auditor":
            challenge["audit_context"] = audit_context
        if rival is not None:
            challenge["rival_property_id"] = rival
        challenges.append(challenge)
    return challenges


def make_decision(
    opinions: dict[str, dict[str, Any]],
    votes: dict[str, dict[str, Any]],
    candidates: dict[str, float],
    available: set[str],
    missing_agents: list[str],
) -> dict[str, Any]:
    prices = _validate_candidates(candidates)
    unknown_available = available - prices.keys()
    if unknown_available:
        raise PermanentError(f"availability result contains unknown properties: {sorted(unknown_available)}")
    ranking = consolidated_ranking(opinions)
    ranked_available = [row for row in ranking if row["property_id"] in available]
    risk_scores, risk_flags = _risk_evidence(opinions.get("risk"))
    tally = {"KEEP": 0, "SWITCH": 0, "ABSTAIN": 0, "by_property": {}}
    property_votes: Counter[str] = Counter()
    non_abstaining_votes = 0
    for agent, ballot in sorted(votes.items()):
        if agent not in VOTING_AGENTS or not isinstance(ballot, dict):
            raise PermanentError(f"invalid vote from {agent!r}")
        vote, choice = ballot.get("vote"), ballot.get("chosen_property_id")
        if vote not in {"KEEP", "SWITCH", "ABSTAIN"}:
            raise PermanentError(f"{agent} returned an invalid vote")
        if vote == "ABSTAIN":
            if choice is not None:
                raise PermanentError(f"{agent} abstained while naming a property")
        else:
            if not isinstance(choice, str) or choice not in prices:
                raise PermanentError(f"{agent} vote names an unknown property")
            non_abstaining_votes += 1
            property_votes[choice] += 1
        tally[vote] += 1
    tally["by_property"] = dict(sorted(property_votes.items()))
    missing = sorted(set(missing_agents))
    ranked_available_ids = {row["property_id"] for row in ranked_available}
    valid_opinions = [opinion for opinion in opinions.values() if isinstance(opinion, dict)]
    opinion_confidence = [
        float(confidence)
        for opinion in valid_opinions
        if isinstance((confidence := opinion.get("confidence")), int | float)
        and not isinstance(confidence, bool)
        and isfinite(float(confidence))
        and 0 <= confidence <= 1
    ]
    base_confidence = sum(opinion_confidence) / len(opinion_confidence) if opinion_confidence else 0.0
    completeness = len(set(opinions) & ANALYSIS_AGENTS) / len(ANALYSIS_AGENTS)
    recommended = None
    runner_up = None
    outcome = "NO_MATCH"
    decision_rule = "No available candidate was eligible for a recommendation."
    rationale: list[str] = []
    limitations = [f"No response or vote was received from {agent}." for agent in missing]
    confidence = 0.0

    if ranked_available:
        majority_threshold = non_abstaining_votes // 2 + 1
        majority_choice = next(
            (
                property_id
                for property_id, count in sorted(
                    property_votes.items(),
                    key=lambda item: (-item[1], item[0]),
                )
                if count >= majority_threshold
                and property_id in available
                and property_id in ranked_available_ids
            ),
            None,
        )
        if majority_choice is not None:
            recommended = majority_choice
            outcome = "CONSENSUS"
            support = property_votes[majority_choice]
            confidence = base_confidence * (support / non_abstaining_votes) * completeness
            decision_rule = (
                f"A strict majority ({support} of {non_abstaining_votes} non-abstaining votes) "
                f"selected {recommended}."
            )
            rationale.append(decision_rule)
        else:
            rule = _apply_written_rule if "risk" in opinions else _apply_rule_without_safety
            recommended, outcome, decision_rule, rule_limitations = rule(
                ranked_available,
                prices,
                risk_scores,
            )
            limitations.extend(rule_limitations)
            if recommended is not None:
                confidence = base_confidence * 0.75 * completeness
                rationale.append(
                    f"The written rule selected {recommended} from the available candidates."
                )
        if recommended is not None:
            confidence = round(min(max(confidence, 0.0), 1.0), 6)
            runner_up = _runner_up(ranked_available, recommended, risk_scores, prices)
    else:
        if candidates and available:
            limitations.append("No available candidate had a round-zero ranking.")
        elif candidates:
            limitations.append("The availability re-check found no available candidates.")

    if recommended is None and not candidates:
        decision_rule = "The parsed pool contained no candidate properties."
        rationale.append(decision_rule)
    elif recommended is None and candidates and not available:
        decision_rule = "No candidate remained available after the stay-date re-check."
        rationale.append(decision_rule)
    elif recommended is None and ranked_available:
        rationale.append("No candidate had sufficient documented safety evidence to pass the written rule.")

    risks = []
    if recommended is not None:
        risks = [
            f"{flag} is flagged by the risk assessment."
            for flag in risk_flags.get(recommended, [])
        ]
    dissent = [
        {
            "agent": agent,
            "vote": ballot["vote"],
            "chosen_property_id": ballot.get("chosen_property_id"),
            "reason": ballot.get("reason", ""),
        }
        for agent, ballot in sorted(votes.items())
        if ballot["vote"] == "ABSTAIN" or ballot.get("chosen_property_id") != recommended
    ]
    if missing and recommended is not None:
        limitations.append(f"The recommendation is partial because these agents were missing: {', '.join(missing)}.")
    if not opinion_confidence and recommended is not None:
        limitations.append("No valid confidence values were present in the round-zero opinions.")
    return {
        "recommended_property_id": recommended,
        "runner_up_property_id": runner_up,
        "confidence": confidence,
        "outcome": outcome,
        "rationale": rationale,
        "risks": risks,
        "dissent": dissent,
        "vote_tally": tally,
        "missing_agents": missing,
        "limitations": limitations,
        "decision_rule_applied": decision_rule,
    }


def final_decision(
    opinions: dict[str, dict[str, Any]],
    votes: dict[str, dict[str, Any]],
    candidates: dict[str, float],
    available: set[str],
    challenged_agents: set[str],
    responding_agents: set[str],
    availability_checked: bool,
) -> dict[str, Any]:
    missing = set(ANALYSIS_AGENTS.difference(opinions))
    missing.update(challenged_agents - votes.keys())
    missing.update(challenged_agents - responding_agents)
    missing_agents = sorted(missing)
    final = make_decision(opinions, votes, candidates, available, missing_agents)
    if missing_agents and final["outcome"] not in {"NO_MATCH", "DEADLOCK_FORCED"}:
        final["outcome"] = "PARTIAL"
    if not availability_checked:
        final["limitations"].append("Availability could not be rechecked because valid stay dates are missing.")
    return final


def _validate_candidates(candidates: dict[str, float]) -> dict[str, float]:
    prices = {}
    for property_id, price in candidates.items():
        if (
            not isinstance(property_id, str)
            or not property_id
            or not isinstance(price, int | float)
            or isinstance(price, bool)
            or not isfinite(float(price))
            or price <= 0
        ):
            raise PermanentError("candidate prices must map property ids to positive finite numbers")
        prices[property_id] = float(price)
    return prices


def _validated_ranking(opinion: dict[str, Any], agent: str) -> list[dict[str, Any]]:
    ranking = opinion.get("ranking")
    if not isinstance(ranking, list) or not ranking:
        raise PermanentError(f"{agent} opinion has no ranking")
    rows = []
    seen = set()
    for row in ranking:
        if not isinstance(row, dict):
            raise PermanentError(f"{agent} opinion contains an invalid ranking row")
        property_id, score = row.get("property_id"), row.get("score")
        if (
            not isinstance(property_id, str)
            or not property_id
            or property_id in seen
            or not isinstance(score, int | float)
            or isinstance(score, bool)
            or not isfinite(float(score))
            or not 0 <= score <= 1
        ):
            raise PermanentError(f"{agent} opinion contains an invalid property score")
        seen.add(property_id)
        rows.append(row)
    return rows


def _risk_evidence(
    opinion: dict[str, Any] | None,
) -> tuple[dict[str, float], dict[str, list[str]]]:
    if opinion is None:
        return {}, {}
    scores: dict[str, float] = {}
    flags: dict[str, list[str]] = {}
    for row in _validated_ranking(opinion, "risk"):
        property_id, score = row["property_id"], row["score"]
        scores[property_id] = float(score)
        row_flags = row.get("flags", [])
        if not isinstance(row_flags, list) or any(not isinstance(flag, str) for flag in row_flags):
            raise PermanentError(f"risk opinion contains invalid flags for {property_id}")
        flags[property_id] = row_flags
    return scores, flags


def _apply_written_rule(
    ranked_available: list[dict[str, Any]],
    prices: dict[str, float],
    risk_scores: dict[str, float],
) -> tuple[str | None, str, str, list[str]]:
    top_score = ranked_available[0]["avg_score"]
    shortlist = [
        row for row in ranked_available
        if top_score - row["avg_score"] <= NEAR_TOP_SCORE_GAP
    ]
    safe = [
        row for row in shortlist
        if row["property_id"] in risk_scores
        and risk_scores[row["property_id"]] >= MINIMUM_SAFETY_SCORE
    ]
    excluded = [
        row["property_id"] for row in shortlist
        if row["property_id"] not in risk_scores
    ]
    limitations = []
    if excluded:
        limitations.append(
            f"Excluded candidates without safety evidence: {', '.join(sorted(excluded))}."
        )
    if not safe:
        limitations.append("No shortlisted candidate had documented safety of at least 0.5.")
        return (
            None,
            "NO_MATCH",
            "The written rule found no shortlisted candidate with documented safety of at least 0.5.",
            limitations,
        )
    ordered = sorted(
        safe,
        key=lambda row: (
            -risk_scores[row["property_id"]],
            prices[row["property_id"]],
            row["property_id"],
        ),
    )
    selected = ordered[0]
    tied = [
        row for row in ordered
        if risk_scores[row["property_id"]] == risk_scores[selected["property_id"]]
        and prices[row["property_id"]] == prices[selected["property_id"]]
    ]
    if len(tied) > 1:
        return (
            selected["property_id"],
            "DEADLOCK_FORCED",
            "The written rule tied on safety and price, so the lexicographically smallest property id was selected.",
            limitations,
        )
    return (
        selected["property_id"],
        "RESOLVED_BY_RULE",
        "The written rule shortlisted candidates within 0.05 of the top score, excluded safety below 0.5, "
        "then selected the highest safety score and lowest price.",
        limitations,
    )


def _apply_rule_without_safety(
    ranked_available: list[dict[str, Any]],
    prices: dict[str, float],
    risk_scores: dict[str, float],
) -> tuple[str | None, str, str, list[str]]:
    top_score = ranked_available[0]["avg_score"]
    shortlist = [
        row for row in ranked_available
        if top_score - row["avg_score"] <= NEAR_TOP_SCORE_GAP
    ]
    ordered = sorted(shortlist, key=lambda row: (prices[row["property_id"]], row["property_id"]))
    selected = ordered[0]
    limitations = [
        "Safety was not assessed because the risk agent did not respond; "
        "check the host and the listing before booking.",
    ]
    tied = [row for row in ordered if prices[row["property_id"]] == prices[selected["property_id"]]]
    if len(tied) > 1:
        return (
            selected["property_id"],
            "DEADLOCK_FORCED",
            "The risk agent did not respond and the written rule tied on price without a safety check, so the "
            "lexicographically smallest property id was selected.",
            limitations,
        )
    return (
        selected["property_id"],
        "RESOLVED_BY_RULE",
        "The risk agent did not respond, so the written rule shortlisted candidates within 0.05 of the top score "
        "and selected the lowest price without a safety check.",
        limitations,
    )


def _runner_up(
    ranked_available: list[dict[str, Any]],
    recommended: str,
    risk_scores: dict[str, float],
    prices: dict[str, float],
) -> str | None:
    if not risk_scores:
        others = [row for row in ranked_available if row["property_id"] != recommended]
        if not others:
            return None
        return min(
            others,
            key=lambda row: (-row["avg_score"], prices[row["property_id"]], row["property_id"]),
        )["property_id"]
    eligible = [
        row for row in ranked_available
        if row["property_id"] != recommended
        and risk_scores.get(row["property_id"], -1) >= MINIMUM_SAFETY_SCORE
    ]
    if not eligible:
        return None
    return min(
        eligible,
        key=lambda row: (
            -row["avg_score"],
            -risk_scores[row["property_id"]],
            prices[row["property_id"]],
            row["property_id"],
        ),
    )["property_id"]
