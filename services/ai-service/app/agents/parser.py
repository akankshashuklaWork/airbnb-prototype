from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Protocol

import httpx
from platform_kit import PermanentError, TransientError

from ..harness.runner import Context, Output
from .requirements import OllamaParser, Requirements, parse_request

MAX_POOL_SIZE = 40


def _stated_limits(requirements: Requirements) -> str:
    """Names the hard limits the guest stated (budget, amenities, rating), for the no-match warning."""
    limits = []
    if requirements.max_price_per_night is not None:
        limits.append(f"budget of ${requirements.max_price_per_night:g} per night")
    if requirements.required_amenities:
        limits.append("required amenities (" + ", ".join(requirements.required_amenities) + ")")
    if requirements.min_rating is not None:
        limits.append(f"minimum rating of {requirements.min_rating:g}")
    return ", ".join(limits)


NO_DATES = (
    "No stay dates were given, so availability is not checked. "
    "Add check-in and check-out dates before booking."
)


class PropertySearch(Protocol):
    def search(self, requirements: Requirements) -> list[dict[str, Any]]: ...


class PoolStore(Protocol):
    def save(self, pool: dict[str, Any]) -> dict[str, Any]: ...


class HttpPropertySearch:
    def __init__(self, base_url: str, *, timeout: float = 5.0, client: httpx.Client | None = None):
        self.client = client or httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)

    def search(self, requirements: Requirements) -> list[dict[str, Any]]:
        body = {
            "city": requirements.city,
            "check_in": requirements.check_in.isoformat() if requirements.check_in else None,
            "check_out": requirements.check_out.isoformat() if requirements.check_out else None,
            "guests": requirements.guests,
            "page": 1,
            "page_size": MAX_POOL_SIZE,
            "sort": "rating_desc",
        }
        # The guest's stated limits are hard constraints on the pool. Without them a listing over budget or missing a
        # requested amenity could still be ranked first (D9 approval study). Each one is sent only when the guest
        # stated it; property-service applies price <= max, ALL amenities, rating >= min.
        if requirements.max_price_per_night is not None:
            body["max_price"] = requirements.max_price_per_night
        if requirements.required_amenities:
            body["amenities"] = list(requirements.required_amenities)
        if requirements.min_rating is not None:
            body["min_rating"] = requirements.min_rating
        try:
            response = self.client.post("/properties/search", json=body)
        except httpx.TransportError as exc:
            raise TransientError(f"property-service unreachable: {type(exc).__name__}") from exc
        if response.status_code >= 500 or response.status_code == 429:
            raise TransientError(f"property-service answered {response.status_code}")
        if response.status_code != 200:
            raise PermanentError(f"property-service refused search: {response.status_code} {response.text[:200]}")
        try:
            properties = response.json()["data"]
            if not isinstance(properties, list) or any(
                not isinstance(item, dict) or not isinstance(item.get("property_id"), str)
                for item in properties
            ):
                raise ValueError("search data is not a list of properties with property_id")
        except (ValueError, KeyError, TypeError) as exc:
            raise PermanentError(f"property-service returned an unreadable search result: {exc}") from exc
        return properties[:MAX_POOL_SIZE]


class MongoPoolStore:
    def __init__(self, database):
        self.pools = database["property_pools"]

    def ensure_indexes(self) -> None:
        self.pools.create_index("pool_id", unique=True)

    def save(self, pool: dict[str, Any]) -> dict[str, Any]:
        from pymongo.errors import DuplicateKeyError

        try:
            self.pools.insert_one(pool)
            return pool
        except DuplicateKeyError as exc:
            existing = self.pools.find_one({"pool_id": pool["pool_id"]}, {"_id": 0})
            if (
                existing is None
                or existing.get("task_id") != pool["task_id"]
                or existing.get("trace_id") != pool["trace_id"]
            ):
                raise PermanentError(f"pool id {pool['pool_id']} already belongs to a different task") from exc
            return existing


class ParserAgent:
    name = "parser"
    input_events = frozenset({"ai.requests.created"})

    def __init__(
        self,
        property_search: PropertySearch,
        pool_store: PoolStore,
        llm: OllamaParser | None = None,
        *,
        clock=lambda: datetime.now(UTC),
    ):
        self.property_search = property_search
        self.pool_store = pool_store
        self.llm = llm
        self.clock = clock

    def handle(self, envelope: dict[str, Any], ctx: Context) -> list[Output]:
        payload = envelope["payload"]
        task_id = payload["task_id"]
        parsed = parse_request(payload["request_text"], self.llm)
        requirements, warnings, parser = parsed.requirements, parsed.warnings, parsed.parser
        pool_id = f"pool-{task_id}"
        requirements_complete = requirements.city is not None and requirements.guests is not None
        can_search = requirements_complete and not parsed.search_blocked
        if can_search:
            ctx.guard.check("read_pool")
        ctx.guard.check("write_pool")
        properties = self.property_search.search(requirements)[:MAX_POOL_SIZE] if can_search else []
        if can_search and not properties:
            limits = _stated_limits(requirements)
            message = "No active properties matched the available location, date, and guest-count requirements"
            if limits:
                message += (
                    f" together with your {limits}. "
                    "Try a higher budget, fewer required amenities or a lower minimum rating."
                )
            else:
                message += "."
            warnings.append(message)
        if properties and requirements.check_in is None:
            warnings = [*warnings, NO_DATES]
        pool = {
            "pool_id": pool_id,
            "task_id": task_id,
            "trace_id": envelope["trace_id"],
            "requirements": requirements.model_dump(mode="json"),
            "properties": properties,
            "parser": parser,
            "warnings": warnings,
            "created_at": self.clock().isoformat(),
        }
        saved = self.pool_store.save(pool)
        return [
            Output(
                "ai.requests.parsed",
                {
                    "requirements": saved["requirements"],
                    "pool_id": pool_id,
                    "pool_size": len(saved["properties"]),
                    "parser": saved["parser"],
                    "warnings": saved["warnings"],
                },
            )
        ]
