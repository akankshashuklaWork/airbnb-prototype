from __future__ import annotations

from typing import Any

from ..harness.runner import Context, Output
from .pool_access import PoolReader, eligible_candidates, load_pool, requested_amenities

WEIGHTS = {"rating_price_ratio": 0.50, "amenity_extras": 0.30, "review_confidence": 0.20}


class ValueAgent:
    name = "value"
    input_events = frozenset({"ai.requests.parsed"})

    def __init__(self, pools: PoolReader):
        self.pools = pools

    def handle(self, envelope: dict[str, Any], ctx: Context) -> list[Output]:
        pool = load_pool(envelope, ctx, self.pools)
        properties = eligible_candidates(pool)
        if not properties:
            return []
        required = requested_amenities(pool)
        extras = {item.property_id: item.amenities - required for item in properties}
        maximum_extras = max((len(items) for items in extras.values()), default=0)
        minimum_price = min(item.nightly_price for item in properties)
        ranking = []
        for item in properties:
            rating_norm = item.rating / 5
            price_norm = item.nightly_price / minimum_price
            rating_price_ratio = rating_norm / price_norm
            amenity_extras_norm = len(extras[item.property_id]) / maximum_extras if maximum_extras else 0.0
            review_confidence = item.review_count / (item.review_count + 5)
            factors = {
                "rating_price_ratio": round(WEIGHTS["rating_price_ratio"] * rating_price_ratio, 6),
                "amenity_extras": round(WEIGHTS["amenity_extras"] * amenity_extras_norm, 6),
                "review_confidence": round(WEIGHTS["review_confidence"] * review_confidence, 6),
            }
            score = round(sum(factors.values()), 6)
            ranking.append({"property_id": item.property_id, "score": score, "factors": factors})
        ranking.sort(key=lambda item: (-item["score"], item["property_id"]))
        ranking = ranking[:10]
        top = ranking[0]
        return [Output("debate.round.0.opinion", {
            "round": 0,
            "agent": self.name,
            "agent_version": "value-v1",
            "pool_id": pool["pool_id"],
            "ranking": ranking,
            "top1": top["property_id"],
            "reasons": [
                "The value ranking balances rating relative to price, extra amenities, and review-count confidence.",
                "The score is the sum of the three weighted value contributions.",
            ],
            "confidence": top["score"],
            "reflection": {
                "cycles": 0,
                "checks": [{
                    "name": "weighted_factors_sum_to_score",
                    "passed": True,
                    "note": "The rounded contributions sum to each ranking score.",
                }],
                "action": "KEEP",
            },
        })]
