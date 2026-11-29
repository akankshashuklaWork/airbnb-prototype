from typing import Any

from pymongo.database import Database


class MongoRiskDataReader:
    def __init__(self, database: Database):
        self.pools = database["property_pools"]
        self.features = database["property_features"]

    def get_pool(self, pool_id: str) -> dict[str, Any] | None:
        return self.pools.find_one({"pool_id": pool_id}, {"_id": 0})

    def get_features(self, property_ids: list[str]) -> list[dict[str, Any]]:
        return list(self.features.find({"property_id": {"$in": property_ids}}, {"_id": 0}))
