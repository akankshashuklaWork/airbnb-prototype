"""Reviews and their two independent durable Kafka event slots share one Mongo document."""

from datetime import UTC, datetime
from uuid import uuid4

from api_contract import ApiError, ErrorCode
from event_contracts import make_envelope, validate_envelope
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

REVIEW_FIELDS = (
    "review_id",
    "reservation_id",
    "property_id",
    "guest_id",
    "host_id",
    "rating",
    "review_text",
    "categories",
    "created_datetime",
    "response_text",
    "response_datetime",
)


def public_review(document):
    return {key: document[key] for key in REVIEW_FIELDS if key in document}


def event_slot(topic, review, actor_id, trace_id, timestamp):
    fields = ("review_id", "reservation_id", "property_id", "guest_id", "host_id", "rating")
    if topic == "review.responded":
        fields = ("review_id", "property_id", "host_id")
    event = make_envelope(
        topic,
        "review",
        review["review_id"],
        {key: review[key] for key in fields},
        actor_id=actor_id,
        idempotency_key=f"{review['review_id']}:{topic}",
        trace_id=trace_id,
        timestamp=timestamp.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
    )
    validate_envelope(event, topic)
    return {"event": event, "published": False}


class MongoStore:
    def __init__(self, database):
        self.database, self.reviews = database, database.reviews

    def ensure_indexes(self):
        self.reviews.create_index("review_id", unique=True)
        self.reviews.create_index("reservation_id", unique=True)
        self.reviews.create_index([("property_id", 1), ("created_datetime", -1)])
        self.reviews.create_index([("host_id", 1), ("created_datetime", -1)])
        for slot in ("created", "responded"):
            self.reviews.create_index([(f"outbox.{slot}.published", 1), ("created_datetime", 1)])

    def get(self, review_id):
        document = self.reviews.find_one({"review_id": review_id})
        if document is None:
            raise ApiError.not_found(ErrorCode.REVIEW_NOT_FOUND, "Review not found")
        return document

    def create(self, body, stay, trace_id):
        now = datetime.now(UTC)
        now = now.replace(microsecond=now.microsecond // 1000 * 1000)
        document = {
            "review_id": f"review-{uuid4()}",
            **{key: stay[key] for key in ("reservation_id", "property_id", "guest_id", "host_id")},
            "rating": body.rating,
            "review_text": body.review_text,
            "created_datetime": now,
            "response_text": None,
            "response_datetime": None,
        }
        if body.categories is not None:
            document["categories"] = body.categories
        document["outbox"] = {"created": event_slot("review.created", document, stay["guest_id"], trace_id, now)}
        try:
            self.reviews.insert_one(document)
        except DuplicateKeyError as exc:
            raise ApiError.conflict(ErrorCode.ALREADY_REVIEWED, "This reservation already has a review") from exc
        return public_review(document)

    def respond(self, review, body, host_id, trace_id):
        now = datetime.now(UTC)
        slot = event_slot("review.responded", review | {"host_id": host_id}, host_id, trace_id, now)
        result = self.reviews.find_one_and_update(
            {"review_id": review["review_id"], "response_text": None},
            {"$set": {"response_text": body.response_text, "response_datetime": now, "outbox.responded": slot}},
            return_document=ReturnDocument.AFTER,
        )
        if result is None:
            raise ApiError.conflict(ErrorCode.ALREADY_RESPONDED, "This review already has a host response")
        return public_review(result)

    def by_property(self, body):
        query = {"property_id": body.property_id}
        filtered = {"rating": {"$gte": body.min_rating}} if body.min_rating is not None else {}
        result = next(
            self.reviews.aggregate(
                [
                    {"$match": query},
                    {
                        "$facet": {
                            "summary": [{"$group": {"_id": None, "count": {"$sum": 1}, "average": {"$avg": "$rating"}}}],
                            "total": [{"$match": filtered}, {"$count": "count"}],
                            "rows": [
                                {"$match": filtered},
                                {"$sort": {"created_datetime": -1, "review_id": 1}},
                                {"$skip": (body.page - 1) * body.page_size},
                                {"$limit": body.page_size},
                                {"$project": {"_id": 0, **dict.fromkeys(REVIEW_FIELDS, 1)}},
                            ],
                        }
                    },
                ]
            )
        )
        summary = result["summary"][0] if result["summary"] else {"count": 0, "average": 0}
        summary.pop("_id", None)
        total = result["total"][0]["count"] if result["total"] else 0
        return result["rows"], total, summary
