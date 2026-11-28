from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Any, Protocol

from platform_kit import PermanentError
from pymongo.database import Database

from ..harness.runner import Context


class PoolReader(Protocol):
    def get(self, pool_id: str) -> dict[str, Any] | None: ...


class MongoPoolReader:
    def __init__(self, database: Database):
        self.pools = database["property_pools"]

    def get(self, pool_id: str) -> dict[str, Any] | None:
        return self.pools.find_one({"pool_id": pool_id}, {"_id": 0})


@dataclass(frozen=True)
class Candidate:
    property_id: str
    city: str
    property_type: str
    nightly_price: float
    capacity: int
    rating: float
    review_count: int
    amenities: frozenset[str]


def load_pool(envelope: dict[str, Any], ctx: Context, reader: PoolReader) -> dict[str, Any]:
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
    pool = reader.get(pool_id)
    if pool is None:
        raise PermanentError(f"pool {pool_id} was not found")
    if pool.get("pool_id") != pool_id or pool.get("task_id") != task_id or pool.get("trace_id") != trace_id:
        raise PermanentError(f"pool {pool_id} does not belong to this task and trace")
    properties = pool.get("properties")
    requirements = pool.get("requirements")
    pool_size = payload.get("pool_size")
    if not isinstance(properties, list) or not isinstance(requirements, dict):
        raise PermanentError(f"pool {pool_id} has invalid contents")
    if not isinstance(pool_size, int) or isinstance(pool_size, bool) or pool_size != len(properties):
        raise PermanentError(f"pool {pool_id} size does not match the parsed event")
    if payload.get("requirements") != requirements:
        raise PermanentError(f"pool {pool_id} requirements do not match the parsed event")
    property_ids = [item.get("property_id") for item in properties if isinstance(item, dict)]
    if len(property_ids) != len(properties) or any(not isinstance(item, str) or not item for item in property_ids):
        raise PermanentError(f"pool {pool_id} contains an invalid property")
    if len(set(property_ids)) != len(property_ids) or set(property_ids) != ctx.pool_ids:
        raise PermanentError(f"pool {pool_id} property ids do not match the task context")
    return pool


def candidates(pool: dict[str, Any]) -> list[Candidate]:
    result: list[Candidate] = []
    seen: set[str] = set()
    for item in pool["properties"]:
        property_id = item["property_id"]
        if property_id in seen:
            raise PermanentError(f"pool contains duplicate property {property_id}")
        seen.add(property_id)
        city = item.get("city")
        if not isinstance(city, str) or not city.strip():
            raise PermanentError(f"property {property_id} has no city")
        property_type = item.get("property_type")
        if not isinstance(property_type, str) or not property_type.strip():
            raise PermanentError(f"property {property_id} has no property_type")
        price = _number(item.get("nightly_price"), f"property {property_id} nightly_price", 0.000001, None)
        capacity = item.get("capacity")
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity < 1:
            raise PermanentError(f"property {property_id} has an invalid capacity")
        rating = _number(item.get("rating"), f"property {property_id} rating", 0, 5)
        review_count = item.get("review_count")
        if not isinstance(review_count, int) or isinstance(review_count, bool) or review_count < 0:
            raise PermanentError(f"property {property_id} has an invalid review_count")
        amenities = item.get("amenities")
        if not isinstance(amenities, list) or any(not isinstance(value, str) or not value.strip() for value in amenities):
            raise PermanentError(f"property {property_id} has invalid amenities")
        result.append(Candidate(
            property_id=property_id,
            city=city,
            property_type=property_type,
            nightly_price=price,
            capacity=capacity,
            rating=rating,
            review_count=review_count,
            amenities=frozenset(value.strip().casefold() for value in amenities),
        ))
    return result


def eligible_candidates(pool: dict[str, Any]) -> list[Candidate]:
    requirements = pool["requirements"]
    city = requirements.get("city")
    guests = requirements.get("guests")
    if city is None or guests is None:
        return []
    if not isinstance(city, str) or not city.strip():
        raise PermanentError("pool has an invalid city requirement")
    if not isinstance(guests, int) or isinstance(guests, bool) or guests < 1:
        raise PermanentError("pool has an invalid guest requirement")
    property_types = requirements.get("property_types", [])
    if not isinstance(property_types, list) or any(not isinstance(item, str) or not item.strip() for item in property_types):
        raise PermanentError("pool has invalid property type requirements")
    allowed_types = {item.strip().casefold() for item in property_types}
    minimum_rating = requirements.get("min_rating")
    if minimum_rating is not None:
        minimum_rating = _number(minimum_rating, "min_rating", 0, 5)
    return [
        candidate for candidate in candidates(pool)
        if candidate.city.strip().casefold() == city.strip().casefold()
        and candidate.capacity >= guests
        and (not allowed_types or candidate.property_type.strip().casefold() in allowed_types)
        and (minimum_rating is None or candidate.rating >= minimum_rating)
    ]


def requested_amenities(pool: dict[str, Any]) -> set[str]:
    amenities = pool["requirements"].get("required_amenities", [])
    if not isinstance(amenities, list) or any(not isinstance(item, str) or not item.strip() for item in amenities):
        raise PermanentError("required_amenities must be a list of non-empty strings")
    return {item.strip().casefold() for item in amenities}


def validated_number(value: Any, label: str, minimum: float, maximum: float | None = None) -> float:
    return _number(value, label, minimum, maximum)


def _number(value: Any, label: str, minimum: float, maximum: float | None) -> float:
    if isinstance(value, bool):
        raise PermanentError(f"{label} must be a finite number")
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise PermanentError(f"{label} must be a finite number") from exc
    if not isfinite(number) or number < minimum or maximum is not None and number > maximum:
        raise PermanentError(f"{label} is outside its valid range")
    return number


def factors_sum_check(ranking: list[dict[str, Any]]) -> dict[str, Any]:
    """The reflection check for a ranking: every property's factors really add up to its score (to 6 decimals)."""
    passed = all(abs(sum(item["factors"].values()) - item["score"]) <= 0.000001 for item in ranking)
    return {
        "name": "weighted_factors_sum_to_score",
        "passed": passed,
        "note": ("The rounded contributions sum to each ranking score." if passed
                 else "At least one ranking score differs from the sum of its factors."),
    }
