from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol

from .rules import SOURCE

# A feature document may be replaced by a computed one when it came from here, from the synthetic seed, or from nowhere.
# Documents with any other source (constructed test cases, imported data) are left alone.
REPLACEABLE = (None, SOURCE, "synthetic-seed")


class FeatureStore(Protocol):
    def upsert_reservation(self, reservation_id: str, fields: dict[str, Any]) -> None: ...
    def upsert_review(self, review_id: str, fields: dict[str, Any]) -> None: ...
    def reservations_of_host(self, host_id: str) -> list[dict[str, Any]]: ...
    def reviews_of_property(self, property_id: str) -> list[dict[str, Any]]: ...
    def write_features(self, document: dict[str, Any]) -> None: ...


class MongoFeatureStore:
    def __init__(self, database):
        self.reservations = database["feature_reservations"]
        self.reviews = database["feature_reviews"]
        self.features = database["property_features"]

    def ensure_indexes(self) -> None:
        self.reservations.create_index("reservation_id", unique=True)
        self.reservations.create_index("host_id")
        self.reviews.create_index("review_id", unique=True)
        self.reviews.create_index("property_id")
        self.features.create_index("property_id", unique=True)
        self.features.create_index("host_id")

    def upsert_reservation(self, reservation_id: str, fields: dict[str, Any]) -> None:
        self.reservations.update_one({"reservation_id": reservation_id}, {"$set": fields}, upsert=True)

    def upsert_review(self, review_id: str, fields: dict[str, Any]) -> None:
        self.reviews.update_one({"review_id": review_id}, {"$set": fields}, upsert=True)

    def reservations_of_host(self, host_id: str) -> list[dict[str, Any]]:
        return list(self.reservations.find({"host_id": host_id}, {"_id": 0}))

    def reviews_of_property(self, property_id: str) -> list[dict[str, Any]]:
        return list(self.reviews.find({"property_id": property_id}, {"_id": 0}))

    def write_features(self, document: dict[str, Any]) -> None:
        """Write this property's document, and refresh the host figures on the host's other computed documents."""
        from pymongo.errors import DuplicateKeyError

        property_id, host_id = document["property_id"], document["host_id"]
        guard = {"property_id": property_id, "source": {"$in": list(REPLACEABLE)}}
        try:
            self.features.update_one(guard, {"$set": document}, upsert=True)
        except DuplicateKeyError:
            # the property has a document from another source: leave it
            return
        host_fields = {key: value for key, value in document.items()
                       if key.startswith(("host_", "response_")) and key != "host_id"}
        self.features.update_many(
            {"host_id": host_id, "source": document["source"], "property_id": {"$ne": property_id}},
            {"$set": host_fields | {"computed_at": document["computed_at"]}},
        )


def parse_time(value: str) -> datetime:
    from datetime import UTC

    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)
