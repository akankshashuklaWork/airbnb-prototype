from __future__ import annotations

from typing import Any

from platform_kit import PermanentError

from ..harness.runner import Context, Output
from .evidence import DebateEvidenceReader
from .pool_access import PoolReader, eligible_candidates, factors_sum_check, load_pool, requested_amenities, validated_number
from .round2 import respond_and_vote
from .versions import VersionReader, active_weights

WEIGHTS = {"price_fit": 0.35, "amenity_fit": 0.40, "rating_fit": 0.25}
DEFAULT_VERSION = "matcher-v1"


class MatcherAgent:
    name = "matcher"
    input_events = frozenset({"ai.requests.parsed", "debate.round.1.challenge"})

    def __init__(self, pools: PoolReader, evidence: DebateEvidenceReader | None = None,
                 versions: VersionReader | None = None):
        self.pools, self.evidence, self.versions = pools, evidence, versions

    def handle(self, envelope: dict[str, Any], ctx: Context) -> list[Output]:
        if envelope["event_type"] == "debate.round.1.challenge":
            if self.evidence is None:
                raise PermanentError("debate evidence reader is required for challenge handling")
            return respond_and_vote(self.name, envelope, ctx, self.evidence)
        pool = load_pool(envelope, ctx, self.pools)
        properties = eligible_candidates(pool)
        if not properties:
            return []
        version_id, weights = active_weights(self.versions, ctx, self.name, DEFAULT_VERSION, WEIGHTS)
        requirements = pool["requirements"]
        budget = requirements.get("max_price_per_night")
        if budget is not None:
            budget = validated_number(budget, "max_price_per_night", 0)
        lowest_price = min(item.nightly_price for item in properties)
        required = requested_amenities(pool)
        ranking = []
        for item in properties:
            price_fit = min(1.0, budget / item.nightly_price) if budget is not None else lowest_price / item.nightly_price
            amenity_fit = len(required & item.amenities) / len(required) if required else 1.0
            rating_fit = item.rating / 5
            factors = {
                "price_fit": round(weights["price_fit"] * price_fit, 6),
                "amenity_fit": round(weights["amenity_fit"] * amenity_fit, 6),
                "rating_fit": round(weights["rating_fit"] * rating_fit, 6),
            }
            score = round(sum(factors.values()), 6)
            ranking.append({"property_id": item.property_id, "score": score, "factors": factors})
        ranking.sort(key=lambda item: (-item["score"], item["property_id"]))
        ranking = ranking[:10]
        top = ranking[0]
        check = factors_sum_check(ranking)
        return [Output("debate.round.0.opinion", {
            "round": 0,
            "agent": self.name,
            "agent_version": version_id,
            "pool_id": pool["pool_id"],
            "ranking": ranking,
            "top1": top["property_id"],
            "reasons": [
                "The ranking combines affordability, requested amenities, and rating using the documented matcher weights.",
                "City, date availability, and guest capacity are applied when the parser builds the candidate pool.",
            ],
            "confidence": top["score"],
            "reflection": {
                "cycles": 0,
                "checks": [check],
                "action": "KEEP" if check["passed"] else "REJECT",
            },
        })]
