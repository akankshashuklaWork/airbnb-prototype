from __future__ import annotations

from math import isfinite
from statistics import median
from typing import Any, Protocol

from platform_kit import PermanentError

from ..harness.runner import Context, Output
from .evidence import DebateEvidenceReader
from .reflection import (
    SCORE_TOLERANCE,
    Finding,
    action_finding,
    conflict_finding,
    constraint_finding,
    finding,
    reflect,
)
from .round2 import respond_and_vote

CANCELLATION_RATE_THRESHOLD = 0.10
CANCELLATION_MIN_STAYS = 5
CLEANLINESS_COMPLAINT_RATE_THRESHOLD = 0.10
CLEANLINESS_MIN_REVIEWS = 5
PRICE_LOW_MULTIPLIER = 0.5
PRICE_HIGH_MULTIPLIER = 2.0
MIN_RESPONSE_RATE = 80.0
MAX_RESPONSE_TIME_MINUTES = 1440
MIN_RESPONSES = 5
SIGNAL_COUNT = 5


class RiskDataReader(Protocol):
    def get_pool(self, pool_id: str) -> dict[str, Any] | None: ...

    def get_features(self, property_ids: list[str]) -> list[dict[str, Any]]: ...


class RiskAgent:
    name = "risk"
    input_events = frozenset({"ai.requests.parsed", "debate.round.1.challenge"})

    def __init__(self, data: RiskDataReader, evidence: DebateEvidenceReader | None = None, reflection: bool = True):
        self.data, self.evidence, self.reflection = data, evidence, reflection

    def handle(self, envelope: dict[str, Any], ctx: Context) -> list[Output]:
        if envelope["event_type"] == "debate.round.1.challenge":
            if self.evidence is None:
                raise PermanentError("debate evidence reader is required for challenge handling")
            return respond_and_vote(self.name, envelope, ctx, self.evidence)
        pool = _load_pool(envelope, ctx, self.data)
        properties = pool["properties"]
        if not properties:
            return []
        requirements = pool["requirements"]
        required_amenities = _amenities(requirements.get("required_amenities", []))
        property_ids = [item["property_id"] for item in properties]
        ctx.guard.check("read_features")
        features = _load_features(self.data, property_ids, properties)
        prices = [
            _number(item.get("nightly_price"), f"{item['property_id']} nightly_price", 0.000001)
            for item in properties
        ]
        price_median = median(prices)
        ranking = []
        for item, price in zip(properties, prices, strict=True):
            feature = features.get(item["property_id"])
            signals = _evaluate_signals(item, feature, required_amenities, price, price_median)
            assessed = [signal for signal in signals if signal["status"] != "INSUFFICIENT_DATA"]
            if not assessed:
                raise PermanentError(f"property {item['property_id']} has no assessable risk signals")
            factors = {
                signal["name"]: round((1 - signal["risk"]) / len(assessed), 6)
                for signal in assessed
            }
            score = round(sum(factors.values()), 6)
            flags = [signal["name"] for signal in signals if signal["status"] == "FLAGGED"]
            ranking.append({
                "property_id": item["property_id"],
                "score": score,
                "factors": factors,
                "flags": flags,
                "signals": [
                    {key: value for key, value in signal.items() if key != "risk"}
                    for signal in signals
                ],
                "confidence": round(len(assessed) / SIGNAL_COUNT, 6),
            })
        ranking.sort(key=lambda item: (-item["score"], item["property_id"]))
        if self.reflection:
            ranking, reflection = reflect(ranking, lambda entries: risk_checks(entries, pool, ctx.pool_ids))
            ranking = ranking[:10]
        else:
            ranking = ranking[:10]
            check = flags_match_signals_check(ranking)
            reflection = {"cycles": 0, "checks": [check], "action": "KEEP" if check["passed"] else "REJECT"}
        top = ranking[0]
        if top["flags"]:
            top_reason = f"Flagged risk signals for {top['property_id']}: {', '.join(top['flags'])}."
        else:
            top_reason = f"No configured risk thresholds were triggered for {top['property_id']}."
        coverage_reason = (
            f"Risk evidence covers {round(top['confidence'] * SIGNAL_COUNT)} of {SIGNAL_COUNT} signals "
            f"for {top['property_id']}."
        )
        return [Output("debate.round.0.opinion", {
            "round": 0,
            "agent": self.name,
            "agent_version": "risk-v1",
            "pool_id": pool["pool_id"],
            "ranking": ranking,
            "top1": top["property_id"],
            "reasons": [top_reason, coverage_reason],
            "confidence": top["confidence"],
            "reflection": reflection,
        })]


SIGNAL_NAMES = frozenset({
    "repeated_host_cancellations", "cleanliness_complaints", "missing_requested_amenities", "unusual_nightly_price",
    "unresponsive_host",
})


def _evidence_backed(entry: dict[str, Any]) -> bool:
    signals = entry["signals"]
    names = [signal["name"] for signal in signals]
    if len(names) != SIGNAL_COUNT or set(names) != SIGNAL_NAMES:
        return False
    if any(not isinstance(signal.get("evidence"), str) or not signal["evidence"].strip() for signal in signals):
        return False
    assessed = [signal for signal in signals if signal["status"] in ("CLEAR", "FLAGGED")]
    if not assessed or len(assessed) != sum(signal["status"] != "INSUFFICIENT_DATA" for signal in signals):
        return False
    expected = {signal["name"]: round((1.0 if signal["status"] == "CLEAR" else 0.0) / len(assessed), 6)
                for signal in assessed}
    return (
        entry["factors"] == expected
        and entry["confidence"] == round(len(assessed) / SIGNAL_COUNT, 6)
        and abs(sum(entry["factors"].values()) - entry["score"]) <= SCORE_TOLERANCE
    )


def risk_checks(ranking: list[dict[str, Any]], pool: dict[str, Any], pool_ids: set[str]) -> list[Finding]:
    unsupported = [entry["property_id"] for entry in ranking if not _evidence_backed(entry)]
    mismatched = [
        entry["property_id"] for entry in ranking
        if entry["flags"] != [signal["name"] for signal in entry["signals"] if signal["status"] == "FLAGGED"]
    ]
    clear = [index for index, entry in enumerate(ranking) if not entry["flags"]]
    flagged_above_clear = [entry["property_id"] for entry in ranking[:clear[0]]] if clear and clear[0] > 0 else []
    risky = sorted(set(mismatched) | set(flagged_above_clear))
    return [
        constraint_finding(ranking, pool),
        finding("evidence", unsupported,
                "Every score comes from the assessed signals, and each signal has its evidence.",
                "These scores are not backed by their signals"),
        finding("risk", risky,
                "Flags match the signal results and no flagged property ranks above one with no flags.",
                "These properties have flags that do not match their signals or rank above a property with no flags"),
        conflict_finding(ranking),
        action_finding(ranking, pool_ids),
    ]


def _load_pool(envelope: dict[str, Any], ctx: Context, data: RiskDataReader) -> dict[str, Any]:
    payload = envelope.get("payload")
    if not isinstance(payload, dict):
        raise PermanentError("parsed request payload must be an object")
    pool_id = payload.get("pool_id")
    task_id = payload.get("task_id")
    trace_id = envelope.get("trace_id")
    if not isinstance(pool_id, str) or not pool_id:
        raise PermanentError("parsed request has no pool_id")
    if not isinstance(task_id, str) or not task_id or task_id != ctx.task.get("task_id"):
        raise PermanentError("parsed request task_id does not match the task context")
    if not isinstance(trace_id, str) or trace_id != ctx.task.get("trace_id"):
        raise PermanentError("parsed request trace_id does not match the task context")
    ctx.guard.check("read_pool")
    pool = data.get_pool(pool_id)
    if pool is None:
        raise PermanentError(f"pool {pool_id} was not found")
    if pool.get("pool_id") != pool_id or pool.get("task_id") != task_id or pool.get("trace_id") != trace_id:
        raise PermanentError(f"pool {pool_id} does not belong to this task and trace")
    properties = pool.get("properties")
    requirements = pool.get("requirements")
    if not isinstance(properties, list) or not isinstance(requirements, dict):
        raise PermanentError(f"pool {pool_id} has invalid contents")
    pool_size = payload.get("pool_size")
    if (
        not isinstance(pool_size, int)
        or isinstance(pool_size, bool)
        or pool_size != len(properties)
        or payload.get("requirements") != requirements
    ):
        raise PermanentError(f"pool {pool_id} does not match the parsed event")
    property_ids = [item.get("property_id") for item in properties if isinstance(item, dict)]
    if len(property_ids) != len(properties) or any(not isinstance(item, str) or not item for item in property_ids):
        raise PermanentError(f"pool {pool_id} contains an invalid property")
    if len(set(property_ids)) != len(property_ids) or set(property_ids) != ctx.pool_ids:
        raise PermanentError(f"pool {pool_id} property ids do not match the task context")
    return pool


def _load_features(
    data: RiskDataReader,
    property_ids: list[str],
    properties: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    documents = data.get_features(property_ids)
    if not isinstance(documents, list):
        raise PermanentError("property risk features must be returned as a list")
    features: dict[str, dict[str, Any]] = {}
    for document in documents:
        if not isinstance(document, dict):
            raise PermanentError("property risk feature document must be an object")
        property_id = document.get("property_id")
        if not isinstance(property_id, str) or property_id not in property_ids:
            raise PermanentError("property risk feature has an unknown property_id")
        if property_id in features:
            raise PermanentError(f"duplicate risk features for property {property_id}")
        features[property_id] = document
    property_hosts = {
        item["property_id"]: item.get("host_id")
        for item in properties
    }
    for property_id, document in features.items():
        host_id = document.get("host_id")
        if not isinstance(host_id, str) or not host_id:
            raise PermanentError(f"property {property_id} risk features have no host_id")
        if property_hosts[property_id] is not None and property_hosts[property_id] != host_id:
            raise PermanentError(f"property {property_id} risk features belong to a different host")
        _number(document.get("host_cancel_rate"), f"{property_id} host_cancel_rate", 0, 1)
        _count(document.get("host_stay_count"), f"{property_id} host_stay_count")
        _number(
            document.get("cleanliness_complaint_rate"),
            f"{property_id} cleanliness_complaint_rate",
            0,
            1,
        )
        _count(document.get("cleanliness_review_count"), f"{property_id} cleanliness_review_count")
        _number(document.get("response_rate"), f"{property_id} response_rate", 0, 100)
        _count(document.get("response_time"), f"{property_id} response_time")
    return features


def _evaluate_signals(
    property_item: dict[str, Any],
    feature: dict[str, Any] | None,
    required_amenities: set[str],
    price: float,
    price_median: float,
) -> list[dict[str, Any]]:
    property_id = property_item["property_id"]
    amenities = _amenities(property_item.get("amenities"))
    missing_amenities = sorted(required_amenities - amenities)
    if feature is None:
        no_history = "No host or review history is recorded for this property yet."
        cancellation = _no_history_signal("repeated_host_cancellations", no_history)
        cleanliness = _no_history_signal("cleanliness_complaints", no_history)
        responsiveness = _no_history_signal("unresponsive_host", no_history)
        return [cancellation, cleanliness, _amenity_signal(missing_amenities), _price_signal(price, price_median),
                responsiveness]
    cancellation_rate = _number(feature["host_cancel_rate"], f"{property_id} host_cancel_rate", 0, 1)
    stay_count = _count(feature["host_stay_count"], f"{property_id} host_stay_count")
    cleanliness_rate = _number(
        feature["cleanliness_complaint_rate"],
        f"{property_id} cleanliness_complaint_rate",
        0,
        1,
    )
    review_count = _count(feature["cleanliness_review_count"], f"{property_id} cleanliness_review_count")
    response_rate = _number(feature["response_rate"], f"{property_id} response_rate", 0, 100)
    response_time = _count(feature["response_time"], f"{property_id} response_time")
    cancellation = _rate_signal(
        "repeated_host_cancellations",
        cancellation_rate,
        stay_count,
        CANCELLATION_MIN_STAYS,
        CANCELLATION_RATE_THRESHOLD,
        "host stays",
        "cancellation rate",
    )
    cleanliness = _rate_signal(
        "cleanliness_complaints",
        cleanliness_rate,
        review_count,
        CLEANLINESS_MIN_REVIEWS,
        CLEANLINESS_COMPLAINT_RATE_THRESHOLD,
        "cleanliness reviews",
        "complaint rate",
    )
    host_unresponsive = response_rate < MIN_RESPONSE_RATE or response_time > MAX_RESPONSE_TIME_MINUTES
    response_detail = (
        f"Host response rate is {response_rate:g}% and median response time is {response_time} minutes."
    )
    responses = feature.get("response_sample_count")  # computed documents say how many requests the figures rest on
    if type(responses) is int and responses < MIN_RESPONSES:
        responsiveness = _no_history_signal(
            "unresponsive_host", f"Only {responses} host responses are available; {MIN_RESPONSES} are required."
        )
    else:
        responsiveness = {
            "name": "unresponsive_host",
            "status": "FLAGGED" if host_unresponsive else "CLEAR",
            "risk": 1.0 if host_unresponsive else 0.0,
            "evidence": response_detail,
        }
    return [
        cancellation,
        cleanliness,
        _amenity_signal(missing_amenities),
        _price_signal(price, price_median),
        responsiveness,
    ]


def _no_history_signal(name: str, evidence: str) -> dict[str, Any]:
    return {"name": name, "status": "INSUFFICIENT_DATA", "risk": None, "evidence": evidence}


def _amenity_signal(missing_amenities: list[str]) -> dict[str, Any]:
    return {
        "name": "missing_requested_amenities",
        "status": "FLAGGED" if missing_amenities else "CLEAR",
        "risk": 1.0 if missing_amenities else 0.0,
        "evidence": (f"Missing requested amenities: {', '.join(missing_amenities)}." if missing_amenities
                     else "All requested amenities are present."),
    }


def _price_signal(price: float, price_median: float) -> dict[str, Any]:
    flagged = price < PRICE_LOW_MULTIPLIER * price_median or price > PRICE_HIGH_MULTIPLIER * price_median
    where = "outside" if flagged else "within"
    return {
        "name": "unusual_nightly_price",
        "status": "FLAGGED" if flagged else "CLEAR",
        "risk": 1.0 if flagged else 0.0,
        "evidence": f"Nightly price {price:g} is {where} 0.5x to 2x the eligible pool median {price_median:g}.",
    }


def _rate_signal(
    name: str,
    rate: float,
    sample_count: int,
    minimum_sample_count: int,
    threshold: float,
    sample_label: str,
    rate_label: str,
) -> dict[str, Any]:
    if sample_count < minimum_sample_count:
        return {
            "name": name,
            "status": "INSUFFICIENT_DATA",
            "risk": None,
            "evidence": f"Only {sample_count} {sample_label} are available; {minimum_sample_count} are required.",
        }
    flagged = rate >= threshold
    return {
        "name": name,
        "status": "FLAGGED" if flagged else "CLEAR",
        "risk": 1.0 if flagged else 0.0,
        "evidence": f"{rate_label.capitalize()} is {rate:.1%} across {sample_count} {sample_label}.",
    }


def _amenities(value: Any) -> set[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise PermanentError("amenities must be a list of non-empty strings")
    return {item.strip().casefold() for item in value}


def _count(value: Any, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise PermanentError(f"{label} must be a non-negative integer")
    return value


def _number(value: Any, label: str, minimum: float, maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise PermanentError(f"{label} must be a finite number")
    number = float(value)
    if not isfinite(number) or number < minimum or maximum is not None and number > maximum:
        raise PermanentError(f"{label} is outside its valid range")
    return number


def flags_match_signals_check(ranking: list[dict[str, Any]]) -> dict[str, Any]:
    """The reflection check for a ranking: each property's `flags` are exactly its signals whose status is FLAGGED."""
    passed = all(
        item["flags"] == [signal["name"] for signal in item["signals"] if signal["status"] == "FLAGGED"]
        for item in ranking
    )
    return {
        "name": "risk_flags_match_signal_status",
        "passed": passed,
        "note": ("Every flag in the ranking is a signal whose status is FLAGGED, and no flagged signal is missing."
                 if passed else "At least one property's flags differ from its flagged signals."),
    }


def _load_pool(envelope: dict[str, Any], ctx: Context, data: RiskDataReader) -> dict[str, Any]:
    payload = envelope.get("payload")
    if not isinstance(payload, dict):
        raise PermanentError("parsed request payload must be an object")
    pool_id = payload.get("pool_id")
    task_id = payload.get("task_id")
    trace_id = envelope.get("trace_id")
    if not isinstance(pool_id, str) or not pool_id:
        raise PermanentError("parsed request has no pool_id")
    if not isinstance(task_id, str) or not task_id or task_id != ctx.task.get("task_id"):
        raise PermanentError("parsed request task_id does not match the task context")
    if not isinstance(trace_id, str) or trace_id != ctx.task.get("trace_id"):
        raise PermanentError("parsed request trace_id does not match the task context")
    ctx.guard.check("read_pool")
    pool = data.get_pool(pool_id)
    if pool is None:
        raise PermanentError(f"pool {pool_id} was not found")
    if pool.get("pool_id") != pool_id or pool.get("task_id") != task_id or pool.get("trace_id") != trace_id:
        raise PermanentError(f"pool {pool_id} does not belong to this task and trace")
    properties = pool.get("properties")
    requirements = pool.get("requirements")
    if not isinstance(properties, list) or not isinstance(requirements, dict):
        raise PermanentError(f"pool {pool_id} has invalid contents")
    pool_size = payload.get("pool_size")
    if (
        not isinstance(pool_size, int)
        or isinstance(pool_size, bool)
        or pool_size != len(properties)
        or payload.get("requirements") != requirements
    ):
        raise PermanentError(f"pool {pool_id} does not match the parsed event")
    property_ids = [item.get("property_id") for item in properties if isinstance(item, dict)]
    if len(property_ids) != len(properties) or any(not isinstance(item, str) or not item for item in property_ids):
        raise PermanentError(f"pool {pool_id} contains an invalid property")
    if len(set(property_ids)) != len(property_ids) or set(property_ids) != ctx.pool_ids:
        raise PermanentError(f"pool {pool_id} property ids do not match the task context")
    return pool


def _load_features(
    data: RiskDataReader,
    property_ids: list[str],
    properties: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    documents = data.get_features(property_ids)
    if not isinstance(documents, list):
        raise PermanentError("property risk features must be returned as a list")
    features: dict[str, dict[str, Any]] = {}
    for document in documents:
        if not isinstance(document, dict):
            raise PermanentError("property risk feature document must be an object")
        property_id = document.get("property_id")
        if not isinstance(property_id, str) or property_id not in property_ids:
            raise PermanentError("property risk feature has an unknown property_id")
        if property_id in features:
            raise PermanentError(f"duplicate risk features for property {property_id}")
        features[property_id] = document
    property_hosts = {
        item["property_id"]: item.get("host_id")
        for item in properties
    }
    for property_id, document in features.items():
        host_id = document.get("host_id")
        if not isinstance(host_id, str) or not host_id:
            raise PermanentError(f"property {property_id} risk features have no host_id")
        if property_hosts[property_id] is not None and property_hosts[property_id] != host_id:
            raise PermanentError(f"property {property_id} risk features belong to a different host")
        _number(document.get("host_cancel_rate"), f"{property_id} host_cancel_rate", 0, 1)
        _count(document.get("host_stay_count"), f"{property_id} host_stay_count")
        _number(
            document.get("cleanliness_complaint_rate"),
            f"{property_id} cleanliness_complaint_rate",
            0,
            1,
        )
        _count(document.get("cleanliness_review_count"), f"{property_id} cleanliness_review_count")
        _number(document.get("response_rate"), f"{property_id} response_rate", 0, 100)
        _count(document.get("response_time"), f"{property_id} response_time")
    return features


def _evaluate_signals(
    property_item: dict[str, Any],
    feature: dict[str, Any] | None,
    required_amenities: set[str],
    price: float,
    price_median: float,
) -> list[dict[str, Any]]:
    property_id = property_item["property_id"]
    amenities = _amenities(property_item.get("amenities"))
    missing_amenities = sorted(required_amenities - amenities)
    if feature is None:
        no_history = "No host or review history is recorded for this property yet."
        cancellation = _no_history_signal("repeated_host_cancellations", no_history)
        cleanliness = _no_history_signal("cleanliness_complaints", no_history)
        responsiveness = _no_history_signal("unresponsive_host", no_history)
        return [cancellation, cleanliness, _amenity_signal(missing_amenities), _price_signal(price, price_median),
                responsiveness]
    cancellation_rate = _number(feature["host_cancel_rate"], f"{property_id} host_cancel_rate", 0, 1)
    stay_count = _count(feature["host_stay_count"], f"{property_id} host_stay_count")
    cleanliness_rate = _number(
        feature["cleanliness_complaint_rate"],
        f"{property_id} cleanliness_complaint_rate",
        0,
        1,
    )
    review_count = _count(feature["cleanliness_review_count"], f"{property_id} cleanliness_review_count")
    response_rate = _number(feature["response_rate"], f"{property_id} response_rate", 0, 100)
    response_time = _count(feature["response_time"], f"{property_id} response_time")
    cancellation = _rate_signal(
        "repeated_host_cancellations",
        cancellation_rate,
        stay_count,
        CANCELLATION_MIN_STAYS,
        CANCELLATION_RATE_THRESHOLD,
        "host stays",
        "cancellation rate",
    )
    cleanliness = _rate_signal(
        "cleanliness_complaints",
        cleanliness_rate,
        review_count,
        CLEANLINESS_MIN_REVIEWS,
        CLEANLINESS_COMPLAINT_RATE_THRESHOLD,
        "cleanliness reviews",
        "complaint rate",
    )
    host_unresponsive = response_rate < MIN_RESPONSE_RATE or response_time > MAX_RESPONSE_TIME_MINUTES
    response_detail = (
        f"Host response rate is {response_rate:g}% and median response time is {response_time} minutes."
    )
    responses = feature.get("response_sample_count")  # computed documents say how many requests the figures rest on
    if type(responses) is int and responses < MIN_RESPONSES:
        responsiveness = _no_history_signal(
            "unresponsive_host", f"Only {responses} host responses are available; {MIN_RESPONSES} are required."
        )
    else:
        responsiveness = {
            "name": "unresponsive_host",
            "status": "FLAGGED" if host_unresponsive else "CLEAR",
            "risk": 1.0 if host_unresponsive else 0.0,
            "evidence": response_detail,
        }
    return [
        cancellation,
        cleanliness,
        _amenity_signal(missing_amenities),
        _price_signal(price, price_median),
        responsiveness,
    ]


def _no_history_signal(name: str, evidence: str) -> dict[str, Any]:
    return {"name": name, "status": "INSUFFICIENT_DATA", "risk": None, "evidence": evidence}


def _amenity_signal(missing_amenities: list[str]) -> dict[str, Any]:
    return {
        "name": "missing_requested_amenities",
        "status": "FLAGGED" if missing_amenities else "CLEAR",
        "risk": 1.0 if missing_amenities else 0.0,
        "evidence": (f"Missing requested amenities: {', '.join(missing_amenities)}." if missing_amenities
                     else "All requested amenities are present."),
    }


def _price_signal(price: float, price_median: float) -> dict[str, Any]:
    flagged = price < PRICE_LOW_MULTIPLIER * price_median or price > PRICE_HIGH_MULTIPLIER * price_median
    where = "outside" if flagged else "within"
    return {
        "name": "unusual_nightly_price",
        "status": "FLAGGED" if flagged else "CLEAR",
        "risk": 1.0 if flagged else 0.0,
        "evidence": f"Nightly price {price:g} is {where} 0.5x to 2x the eligible pool median {price_median:g}.",
    }


def _rate_signal(
    name: str,
    rate: float,
    sample_count: int,
    minimum_sample_count: int,
    threshold: float,
    sample_label: str,
    rate_label: str,
) -> dict[str, Any]:
    if sample_count < minimum_sample_count:
        return {
            "name": name,
            "status": "INSUFFICIENT_DATA",
            "risk": None,
            "evidence": f"Only {sample_count} {sample_label} are available; {minimum_sample_count} are required.",
        }
    flagged = rate >= threshold
    return {
        "name": name,
        "status": "FLAGGED" if flagged else "CLEAR",
        "risk": 1.0 if flagged else 0.0,
        "evidence": f"{rate_label.capitalize()} is {rate:.1%} across {sample_count} {sample_label}.",
    }


def _amenities(value: Any) -> set[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise PermanentError("amenities must be a list of non-empty strings")
    return {item.strip().casefold() for item in value}


def _count(value: Any, label: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise PermanentError(f"{label} must be a non-negative integer")
    return value


def _number(value: Any, label: str, minimum: float, maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise PermanentError(f"{label} must be a finite number")
    number = float(value)
    if not isfinite(number) or number < minimum or maximum is not None and number > maximum:
        raise PermanentError(f"{label} is outside its valid range")
    return number
