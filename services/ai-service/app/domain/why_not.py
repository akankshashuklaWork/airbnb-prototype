from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from math import floor, isclose
from typing import Any

from platform_kit import PermanentError

from ..agents.chair_decision import consolidated_ranking
from ..agents.matcher import MatcherAgent
from ..agents.parser import MAX_POOL_SIZE
from ..agents.pool_access import eligible_candidates
from ..agents.risk import (
    CANCELLATION_RATE_THRESHOLD,
    CLEANLINESS_COMPLAINT_RATE_THRESHOLD,
    MAX_RESPONSE_TIME_MINUTES,
    MIN_RESPONSE_RATE,
    RiskAgent,
)
from ..agents.value import ValueAgent
from ..harness.guard import ActionGuard
from ..harness.runner import Context

SCORING_AGENTS = ("matcher", "risk", "value")
PRICE_STEPS = 2000
TOLERANCE = 0.000001
RATE_MARGIN = 0.001


class WhyNotError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class _Snapshot:
    def __init__(self, pool: dict[str, Any], features: dict[str, dict[str, Any]]):
        self.pool, self.features = pool, features

    def get(self, pool_id: str) -> dict[str, Any] | None:
        return deepcopy(self.pool) if pool_id == self.pool["pool_id"] else None

    def get_pool(self, pool_id: str) -> dict[str, Any] | None:
        return self.get(pool_id)

    def get_features(self, property_ids: list[str]) -> list[dict[str, Any]]:
        return [deepcopy(self.features[item]) for item in property_ids if item in self.features]


def rescore(
    pool: dict[str, Any],
    features: dict[str, dict[str, Any]],
    agents: set[str],
) -> dict[str, dict[str, Any] | None]:
    snapshot = _Snapshot(pool, features)
    builders = {
        "matcher": lambda: MatcherAgent(snapshot),
        "value": lambda: ValueAgent(snapshot),
        "risk": lambda: RiskAgent(snapshot),
    }
    envelope = {
        "event_type": "ai.requests.parsed",
        "trace_id": pool["trace_id"],
        "payload": {
            "task_id": pool["task_id"],
            "pool_id": pool["pool_id"],
            "pool_size": len(pool["properties"]),
            "requirements": pool["requirements"],
        },
    }
    property_ids = {item["property_id"] for item in pool["properties"]}
    opinions: dict[str, dict[str, Any] | None] = {}
    for name in sorted(agents):
        context = Context(
            {"task_id": pool["task_id"], "trace_id": pool["trace_id"]},
            property_ids,
            ActionGuard(name),
        )
        outputs = builders[name]().handle(envelope, context)
        opinions[name] = outputs[0].payload if outputs else None
    return opinions


def _ranking_rows(opinion: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not isinstance(opinion, dict) or not isinstance(opinion.get("ranking"), list):
        return {}
    return {
        row["property_id"]: row
        for row in opinion["ranking"]
        if isinstance(row, dict) and isinstance(row.get("property_id"), str)
    }


def _consolidated(opinions: dict[str, dict[str, Any] | None]) -> list[dict[str, Any]]:
    present = {agent: opinion for agent, opinion in opinions.items() if opinion is not None}
    return consolidated_ranking(present) if present else []


def _rank_of(ranking: list[dict[str, Any]], property_id: str) -> int | None:
    return next(
        (index + 1 for index, row in enumerate(ranking) if row["property_id"] == property_id),
        None,
    )


def _score_of(ranking: list[dict[str, Any]], property_id: str) -> float:
    return next((row["avg_score"] for row in ranking if row["property_id"] == property_id), 0.0)


def constraint_failures(pool: dict[str, Any], property_id: str) -> list[dict[str, Any]]:
    item = next(row for row in pool["properties"] if row["property_id"] == property_id)
    return requirement_failures(pool["requirements"], item)


def requirement_failures(requirements: dict[str, Any], item: dict[str, Any]) -> list[dict[str, Any]]:
    failures = []
    city, guests = requirements.get("city"), requirements.get("guests")
    if city is None or guests is None:
        missing = [name for name, value in (("city", city), ("guests", guests)) if value is None]
        return [{"constraint": name, "requested": None, "property_value": item.get(name)} for name in missing]
    if str(item.get("city", "")).strip().casefold() != str(city).strip().casefold():
        failures.append({"constraint": "city", "requested": city, "property_value": item.get("city")})
    if not isinstance(item.get("capacity"), int) or item["capacity"] < guests:
        failures.append({"constraint": "guests", "requested": guests, "property_value": item.get("capacity")})
    allowed = [value for value in requirements.get("property_types") or [] if isinstance(value, str)]
    if allowed and str(item.get("property_type", "")).strip().casefold() not in {
        value.strip().casefold() for value in allowed
    }:
        failures.append({
            "constraint": "property_types",
            "requested": allowed,
            "property_value": item.get("property_type"),
        })
    minimum = requirements.get("min_rating")
    if minimum is not None and (
        not isinstance(item.get("rating"), int | float) or item["rating"] < minimum
    ):
        failures.append({"constraint": "min_rating", "requested": minimum, "property_value": item.get("rating")})
    return failures


def factor_deltas(
    opinions: dict[str, dict[str, Any]],
    property_id: str,
    winner_id: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    agents = len(opinions)
    agent_scores, factors = [], []
    for agent in sorted(opinions):
        ranking = _ranking_rows(opinions[agent])
        mine, theirs = ranking.get(property_id), ranking.get(winner_id)
        mine_factors = (mine or {}).get("factors") or {}
        their_factors = (theirs or {}).get("factors") or {}
        for name in sorted(set(mine_factors) | set(their_factors)):
            own, other = float(mine_factors.get(name, 0.0)), float(their_factors.get(name, 0.0))
            factors.append({
                "agent": agent,
                "factor": name,
                "this": own,
                "winner": other,
                "delta": round(own - other, 6),
                "consolidated_delta": round((own - other) / agents, 6),
            })
        own_score = float((mine or {}).get("score", 0.0))
        other_score = float((theirs or {}).get("score", 0.0))
        agent_scores.append({
            "agent": agent,
            "this": own_score,
            "winner": other_score,
            "delta": round(own_score - other_score, 6),
            "this_ranked": mine is not None,
            "winner_ranked": theirs is not None,
        })
    return agent_scores, factors


def compare_opinions(
    stored: dict[str, dict[str, Any]],
    recomputed: dict[str, dict[str, Any] | None],
) -> list[dict[str, Any]]:
    differences = []
    for agent in sorted(stored):
        old = _ranking_rows(stored[agent])
        new = _ranking_rows(recomputed.get(agent))
        if recomputed.get(agent) is None:
            differences.append({"agent": agent, "property_id": None, "detail": "agent produced no ranking"})
            continue
        for property_id in sorted(set(old) | set(new)):
            before, after = old.get(property_id), new.get(property_id)
            if before is None or after is None:
                differences.append({"agent": agent, "property_id": property_id, "detail": "ranked in only one run"})
            elif not isclose(float(before["score"]), float(after["score"]), abs_tol=TOLERANCE) or any(
                not isclose(float(before["factors"].get(name, 0.0)), float(value), abs_tol=TOLERANCE)
                for name, value in after["factors"].items()
            ) or set(before["factors"]) != set(after["factors"]):
                differences.append({"agent": agent, "property_id": property_id, "detail": "score or factors differ"})
    return differences


def apply_change(
    pool: dict[str, Any],
    features: dict[str, dict[str, Any]],
    property_id: str,
    change: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    pool, features = deepcopy(pool), deepcopy(features)
    item = next(row for row in pool["properties"] if row["property_id"] == property_id)
    kind = change["change"]
    if kind == "nightly_price":
        item["nightly_price"] = change["to"]
    elif kind == "amenities":
        item["amenities"] = sorted(set(item.get("amenities") or []) | set(change["add"]))
    elif kind == "risk_signal":
        if property_id not in features:
            raise WhyNotError("FEATURES_MISSING", f"no risk features are stored for {property_id}")
        features[property_id].update(change["to"])
    else:
        raise WhyNotError("UNKNOWN_CHANGE", f"unknown change {kind!r}")
    return pool, features


def _money(value: float) -> str:
    return f"${value:,.2f}"


def describe_change(change: dict[str, Any]) -> tuple[str, str]:
    if change["change"] == "nightly_price":
        return "nightly_price", f"lower the nightly price from {_money(change['from'])} to {_money(change['to'])}"
    if change["change"] == "amenities":
        return "amenities", "offer " + ", ".join(name.replace("_", " ") for name in change["add"])
    return change["signal"], f"clear the {change['signal'].replace('_', ' ')} risk signal"


def evaluate_change(
    pool: dict[str, Any],
    features: dict[str, dict[str, Any]],
    agents: set[str],
    property_id: str,
    change: dict[str, Any],
) -> dict[str, Any]:
    changed_pool, changed_features = apply_change(pool, features, property_id, change)
    ranking = _consolidated(rescore(changed_pool, changed_features, agents))
    rank = _rank_of(ranking, property_id)
    factor, needed = describe_change(change)
    return {
        **change,
        "factor": factor,
        "needed_change": needed,
        "flips": rank == 1,
        "new_rank": rank,
        "new_score": _score_of(ranking, property_id),
        "new_leader": ranking[0]["property_id"] if ranking else None,
        "new_leader_score": ranking[0]["avg_score"] if ranking else None,
    }


def _price_candidates(price: float) -> tuple[float, list[float]]:
    step = 1.0 if price <= PRICE_STEPS else round(price / PRICE_STEPS, 2)
    start = floor(price) if step == 1.0 and price != floor(price) else price - step
    candidates = []
    value = round(start, 2)
    while value >= 1 and len(candidates) < PRICE_STEPS:
        candidates.append(value)
        value = round(value - step, 2)
    return step, candidates


def price_change(
    pool: dict[str, Any],
    features: dict[str, dict[str, Any]],
    agents: set[str],
    property_id: str,
) -> dict[str, Any]:
    item = next(row for row in pool["properties"] if row["property_id"] == property_id)
    current = float(item["nightly_price"])
    step, candidates = _price_candidates(current)
    for value in candidates:
        result = evaluate_change(
            pool, features, agents, property_id, {"change": "nightly_price", "from": current, "to": value}
        )
        if result["flips"]:
            return {**result, "step": step}
    lowest = candidates[-1] if candidates else current
    result = evaluate_change(
        pool, features, agents, property_id, {"change": "nightly_price", "from": current, "to": lowest}
    )
    return {**result, "step": step, "flips": False}


def amenity_changes(
    pool: dict[str, Any],
    features: dict[str, dict[str, Any]],
    agents: set[str],
    property_id: str,
) -> list[dict[str, Any]]:
    item = next(row for row in pool["properties"] if row["property_id"] == property_id)
    requested = {
        value.strip().casefold()
        for value in pool["requirements"].get("required_amenities") or []
        if isinstance(value, str) and value.strip()
    }
    have = {value.strip().casefold() for value in item.get("amenities") or [] if isinstance(value, str)}
    missing = sorted(requested - have)
    options = [[name] for name in missing]
    if len(missing) > 1:
        options.append(missing)
    return [
        evaluate_change(pool, features, agents, property_id, {"change": "amenities", "add": option})
        for option in options
    ]


def risk_changes(
    pool: dict[str, Any],
    features: dict[str, dict[str, Any]],
    agents: set[str],
    property_id: str,
    risk_opinion: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    if "risk" not in agents or property_id not in features:
        return []
    row = _ranking_rows(risk_opinion).get(property_id)
    flagged = set((row or {}).get("flags") or [])
    current = features[property_id]
    targets = {
        "repeated_host_cancellations": {
            "host_cancel_rate": round(CANCELLATION_RATE_THRESHOLD - RATE_MARGIN, 6),
        },
        "cleanliness_complaints": {
            "cleanliness_complaint_rate": round(CLEANLINESS_COMPLAINT_RATE_THRESHOLD - RATE_MARGIN, 6),
        },
        "unresponsive_host": {
            "response_rate": max(float(current.get("response_rate", 0)), MIN_RESPONSE_RATE),
            "response_time": min(int(current.get("response_time", 0)), MAX_RESPONSE_TIME_MINUTES),
        },
    }
    changes = []
    for signal in sorted(flagged & set(targets)):
        before = {key: current.get(key) for key in targets[signal]}
        changes.append(evaluate_change(
            pool, features, agents, property_id,
            {"change": "risk_signal", "signal": signal, "from": before, "to": targets[signal]},
        ))
    return changes


def readable(text: str, pool: dict[str, Any], listing: dict[str, Any] | None = None) -> str:
    """Show the listing's title instead of its id in a sentence a guest will read (the id stays when there is no title).

    Titles are not unique (the dev data has several "E2E loft"), so a shared title gets its nightly price, and its last
    four id characters if the price is shared too; otherwise a sentence could name two listings the same way.
    """
    items = [item for item in pool.get("properties") or [] if isinstance(item, dict)
             and isinstance(item.get("property_id"), str)]
    if isinstance(listing, dict) and isinstance(listing.get("property_id"), str) and not any(
            item["property_id"] == listing["property_id"] for item in items):
        items.append(listing)
    titled = {item["property_id"]: item["title"].strip() for item in items
              if isinstance(item.get("title"), str) and item["title"].strip()}
    shared = {title for title in titled.values() if list(titled.values()).count(title) > 1}
    labels = {}
    for item in items:
        title = titled.get(item["property_id"])
        if title is None:
            continue
        label = title
        if title in shared and isinstance(item.get("nightly_price"), int | float):
            label = f"{title} ({_money(item['nightly_price'])} a night)"
        labels[item["property_id"]] = label
    seen = list(labels.values())
    for property_id, label in list(labels.items()):
        if seen.count(label) > 1:
            tail = f"...{property_id[-4:]}"
            labels[property_id] = f"{label[:-1]}, {tail})" if label.endswith(")") else f"{label} ({tail})"
    for property_id in sorted(labels, key=len, reverse=True):
        text = text.replace(property_id, f"“{labels[property_id]}”")
    return text


def explain(result: dict[str, Any]) -> str:
    property_id, status = result["property_id"], result["status"]
    if status == "RECOMMENDED":
        return f"{property_id} is the recommended property."
    if status in {"FILTERED_OUT", "EXCLUDED_BY_SEARCH"}:
        parts = []
        for failure in result["constraints"]:
            name, requested, value = failure["constraint"], failure["requested"], failure["property_value"]
            if requested is None:
                parts.append(f"the request did not say which {name} you need")
            elif name == "status":
                parts.append(f"it is not listed right now (its status is {value})")
            elif name == "dates":
                parts.append(f"it is not available from {requested[0]} to {requested[1]}")
            elif name == "city":
                parts.append(f"it is in {value} and you asked for {requested}")
            elif name == "guests":
                parts.append(f"it sleeps {value} and you asked for {requested} guests")
            elif name == "property_types":
                parts.append(f"it is a {value} and you asked for {', '.join(requested)}")
            else:
                parts.append(f"it is rated {value} and you asked for at least {requested}")
        return f"{property_id} was not considered because " + "; ".join(parts) + "."
    if status == "NOT_IN_CANDIDATES":
        if result["listed_after_search"]:
            return f"{property_id} matches your request but was listed after the search for this request ran."
        return (
            f"{property_id} matches your request but was not among the {result['candidate_count']} candidates "
            f"that were compared; the search returns at most {result['search_limit']} matches, highest rated first."
        )
    if status == "NOT_AVAILABLE":
        return f"{property_id} was not available for your dates when the recommendation was checked."
    if status == "NO_RECOMMENDATION":
        return f"No property was recommended for this request. {result['decision_rule_applied']}"
    scores = result["scores"]
    if status == "DECIDED_BY_RULE":
        return (
            f"{property_id} had the highest combined score ({scores['this']:.3f}), but the final "
            f"decision chose {result['recommended_property_id']}: {result['decision_rule_applied']}"
        )
    winner = result["recommended_property_id"]
    rank = result["rank"]
    position = f"ranked {rank} of {scores['ranked_count']}" if rank else "was not in any agent's top 10"
    text = (
        f"{property_id} {position} with a combined score of {scores['this']:.3f}; "
        f"{winner} scored {scores['winner']:.3f}."
    )
    gaps = sorted(
        (factor["consolidated_delta"], factor["factor"], factor["agent"])
        for factor in result["factor_deltas"]
        if factor["consolidated_delta"] < 0
    )[:2]
    if gaps:
        text += " The largest gaps were " + " and ".join(
            f"{name.replace('_', ' ')} for the {agent} agent ({delta:+.3f})" for delta, name, agent in gaps
        ) + "."
    phrases = []
    for item in result["flipping_changes"]:
        if item["change"] == "nightly_price":
            phrases.append(f"its nightly price were {_money(item['to'])} instead of {_money(item['from'])}")
        elif item["change"] == "amenities":
            phrases.append(f"it offered {', '.join(name.replace('_', ' ') for name in item['add'])}")
        elif item["change"] == "risk_signal":
            phrases.append(f"its {item['signal'].replace('_', ' ')} risk signal were cleared")
    if not phrases:
        return text + " None of the single changes that were tested would make it rank first."
    text += f" It would rank first if {phrases[0]}."
    for phrase in phrases[1:]:
        text += f" It would also rank first if {phrase}."
    return text


def measured_evidence(result: dict[str, Any]) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    for failure in result["constraints"]:
        evidence.append({
            "measure": failure["constraint"],
            "property_id": result["property_id"],
            "requested": failure["requested"],
            "value": failure["property_value"],
            "source": "stored request and listing facts",
        })
    if result["scores"] is not None:
        for key, property_id in (("this", result["property_id"]), ("winner", result["recommended_property_id"])):
            evidence.append({
                "measure": "combined_score",
                "property_id": property_id,
                "value": result["scores"][key],
                "source": "average of the stored round-0 agent scores",
            })
        for row in result["agent_scores"]:
            for key, property_id in (("this", result["property_id"]), ("winner", result["recommended_property_id"])):
                evidence.append({
                    "measure": f"{row['agent']}_score",
                    "property_id": property_id,
                    "value": row[key],
                    "source": f"stored round-0 opinion of the {row['agent']} agent",
                })
    for change in result["flipping_changes"]:
        evidence.append({
            "measure": "rank_after_change",
            "property_id": result["property_id"],
            "change": change["needed_change"],
            "value": change["new_rank"],
            "source": "matcher, value and risk scoring re-run with the change applied",
        })
    return evidence


def _instant(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)


def _final_payload(task: dict[str, Any], pool: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    if pool.get("task_id") != task.get("task_id") or pool.get("trace_id") != task.get("trace_id"):
        raise WhyNotError("POOL_MISMATCH", "the stored pool does not belong to this task")
    finals = [row for row in rows if row.get("event_type") == "ai.results.final"]
    if not finals:
        raise WhyNotError("RESULT_NOT_READY", "the debate has not produced a result yet")
    return finals[-1]["payload"]


def why_not_outside_pool(
    task: dict[str, Any],
    pool: dict[str, Any],
    rows: list[dict[str, Any]],
    listing: dict[str, Any],
    available: bool | None,
) -> dict[str, Any]:
    final = _final_payload(task, pool, rows)
    property_id = listing["property_id"]
    requirements = pool["requirements"]
    constraints = []
    if listing.get("status") != "ACTIVE":
        constraints.append({"constraint": "status", "requested": "ACTIVE", "property_value": listing.get("status")})
    constraints.extend(requirement_failures(requirements, listing))
    if available is False:
        constraints.append({
            "constraint": "dates",
            "requested": [requirements.get("check_in"), requirements.get("check_out")],
            "property_value": "unavailable",
        })
    listed_at, searched_at = _instant(listing.get("created_datetime")), _instant(pool.get("created_at"))
    listed_after = listed_at is not None and searched_at is not None and listed_at > searched_at
    result = {
        "task_id": task["task_id"],
        "property_id": property_id,
        "status": "EXCLUDED_BY_SEARCH" if constraints else "NOT_IN_CANDIDATES",
        "rank": None,
        "recommended_property_id": final.get("recommended_property_id"),
        "outcome": final.get("outcome"),
        "decision_rule_applied": final.get("decision_rule_applied"),
        "availability": {"recorded": False, "checked": available is not None, "available": available},
        "constraints": constraints,
        "candidate_count": len(pool.get("properties") or []),
        "search_limit": MAX_POOL_SIZE,
        "listed_after_search": listed_after,
        "scores": None,
        "agent_scores": [],
        "factor_deltas": [],
        "changes_tested": [],
        "flipping_change": None,
        "flipping_changes": [],
        "recomputed": None,
        "evidence_source": (
            "The stored request and candidate pool, the listing as property-service returns it now, and a "
            "property-service availability query for the requested dates."
        ),
    }
    result["measured_evidence"] = measured_evidence(result)
    result["explanation_text"] = readable(explain(result), pool, listing)
    return result


def why_not(
    task: dict[str, Any],
    pool: dict[str, Any],
    rows: list[dict[str, Any]],
    features: dict[str, dict[str, Any]],
    property_id: str,
) -> dict[str, Any]:
    final = _final_payload(task, pool, rows)
    pool_ids = [item.get("property_id") for item in pool.get("properties") or [] if isinstance(item, dict)]
    if property_id not in pool_ids:
        raise WhyNotError("PROPERTY_NOT_IN_POOL", f"{property_id} was not part of this request's candidates")
    opinions = {
        row["payload"]["agent"]: row["payload"]
        for row in rows
        if row.get("event_type") == "debate.round.0.opinion"
        and isinstance(row.get("payload"), dict)
        and row["payload"].get("agent") in SCORING_AGENTS
    }
    recommended = final.get("recommended_property_id")
    stored_ranking = _consolidated(opinions)
    inputs = final.get("decision_inputs") if isinstance(final.get("decision_inputs"), dict) else None
    availability: dict[str, Any] = {"recorded": inputs is not None, "checked": None, "available": None}
    if inputs is not None:
        availability["checked"] = inputs.get("availability_checked")
        if inputs.get("availability_checked"):
            availability["available"] = property_id in (inputs.get("available_property_ids") or [])
    result: dict[str, Any] = {
        "task_id": task["task_id"],
        "property_id": property_id,
        "rank": _rank_of(stored_ranking, property_id),
        "recommended_property_id": recommended,
        "outcome": final.get("outcome"),
        "decision_rule_applied": final.get("decision_rule_applied"),
        "availability": availability,
        "constraints": [],
        "scores": None,
        "agent_scores": [],
        "factor_deltas": [],
        "changes_tested": [],
        "flipping_change": None,
        "flipping_changes": [],
        "recomputed": None,
        "evidence_source": (
            "Stored round-0 opinions, the stored property pool and the final result; scores recomputed by "
            "the matcher, value and risk scoring with the stored data."
        ),
    }
    eligible = {candidate.property_id for candidate in eligible_candidates(pool)}
    if property_id == recommended:
        result["status"] = "RECOMMENDED"
    elif property_id not in eligible:
        result["status"] = "FILTERED_OUT"
        result["constraints"] = constraint_failures(pool, property_id)
    elif availability["available"] is False:
        result["status"] = "NOT_AVAILABLE"
    elif recommended is None:
        result["status"] = "NO_RECOMMENDATION"
    elif _rank_of(stored_ranking, property_id) == 1:
        result["status"] = "DECIDED_BY_RULE"
    else:
        result["status"] = "OUTSCORED"
    if result["status"] in {"OUTSCORED", "DECIDED_BY_RULE"} and opinions:
        result["scores"] = {
            "this": _score_of(stored_ranking, property_id),
            "winner": _score_of(stored_ranking, recommended),
            "gap": round(_score_of(stored_ranking, recommended) - _score_of(stored_ranking, property_id), 6),
            "ranked_count": len(stored_ranking),
            "agents": sorted(opinions),
        }
        result["agent_scores"], result["factor_deltas"] = factor_deltas(opinions, property_id, recommended)
        agents = set(opinions)
        try:
            recomputed = rescore(pool, features, agents)
        except PermanentError as exc:
            result["recomputed"] = {"available": False, "matches_stored": False, "error": str(exc), "differences": []}
        else:
            differences = compare_opinions(opinions, recomputed)
            result["recomputed"] = {
                "available": True,
                "matches_stored": not differences,
                "error": None,
                "differences": differences,
            }
            if result["status"] == "OUTSCORED" and not differences:
                tested = [price_change(pool, features, agents, property_id)]
                tested.extend(amenity_changes(pool, features, agents, property_id))
                tested.extend(risk_changes(pool, features, agents, property_id, recomputed.get("risk")))
                result["changes_tested"] = tested
                result["flipping_changes"] = [item for item in tested if item["flips"]]
                result["flipping_change"] = result["flipping_changes"][0] if result["flipping_changes"] else None
    result["measured_evidence"] = measured_evidence(result)
    result["explanation_text"] = readable(explain(result), pool)
    return result
