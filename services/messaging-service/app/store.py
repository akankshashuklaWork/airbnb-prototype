"""Mongo persistence; each message and its pending Kafka envelope are one atomic insert."""

from datetime import UTC, datetime
from uuid import uuid4

from api_contract import ApiError, ErrorCode
from event_contracts import make_envelope, validate_envelope
from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

MESSAGE_FIELDS = ("message_id", "thread_id", "sender_id", "receiver_id", "timestamp", "message_text", "delivery_status")
LEGACY_INDEX = "property_id_1_participants.user_id_1"


def public_message(document):
    return {key: document[key] for key in MESSAGE_FIELDS} if document else None


def ensure_thread_pair_index(threads):
    threads.create_index([("guest_id", 1), ("host_id", 1), ("property_id", 1)], unique=True, name="guest_host_property")


class MongoStore:
    def __init__(self, database):
        self.database = database
        self.threads, self.messages = database.threads, database.messages

    def ensure_indexes(self):
        if LEGACY_INDEX in self.threads.index_information():
            raise RuntimeError(
                "This database still has the old thread index: run `make mongo-migrate` once, then start messaging-service"
            )
        self.threads.create_index("thread_id", unique=True)
        ensure_thread_pair_index(self.threads)
        self.threads.create_index([("participants.user_id", 1), ("last_message_at", -1)])
        self.messages.create_index("message_id", unique=True)
        self.messages.create_index([("thread_id", 1), ("timestamp", 1)])
        self.messages.create_index(
            [("sender_id", 1), ("client_message_id", 1)],
            unique=True,
            partialFilterExpression={"client_message_id": {"$type": "string"}},
        )
        self.messages.create_index([("published", 1), ("timestamp", 1)])

    def open(self, caller, body, property_id):
        guest = caller.sub if caller.role == "guest" else body.participant_id
        host = caller.sub if caller.role == "host" else body.participant_id
        key = {"guest_id": guest, "host_id": host, "property_id": property_id}
        document = {
            **key,
            "thread_id": f"thread-{uuid4()}",
            "reservation_id": body.reservation_id,
            "participants": [{"user_id": guest, "role": "guest"}, {"user_id": host, "role": "host"}],
            "created_datetime": datetime.now(UTC),
        }
        try:
            result = self.threads.update_one(key, {"$setOnInsert": document}, upsert=True)
            created = result.upserted_id is not None
        except DuplicateKeyError:
            created = False
        thread = self.threads.find_one(key)
        if thread is None:
            raise RuntimeError("Thread insert could not be recovered")
        return thread, created

    def owned(self, thread_id, caller):
        thread = self.threads.find_one({"thread_id": thread_id})
        if thread is None:
            raise ApiError.not_found(ErrorCode.THREAD_NOT_FOUND, "Conversation not found")
        if {"user_id": caller.sub, "role": caller.role} not in thread["participants"]:
            raise ApiError.forbidden("You are not part of this conversation", ErrorCode.NOT_A_PARTICIPANT)
        return thread

    def summary(self, thread, user):
        latest = self.messages.find_one({"thread_id": thread["thread_id"]}, sort=[("timestamp", -1)])
        unread = self.messages.count_documents(
            {"thread_id": thread["thread_id"], "receiver_id": user, "delivery_status": {"$ne": "READ"}}
        )
        return {key: thread.get(key) for key in ("thread_id", "participants", "property_id", "reservation_id")} | {
            "last_message": public_message(latest),
            "unread_count": unread,
        }

    def by_user(self, user, page):
        query = {"participants.user_id": user}
        rows = self.threads.aggregate(
            [
                {"$match": query},
                {
                    "$lookup": {
                        "from": "messages",
                        "localField": "thread_id",
                        "foreignField": "thread_id",
                        "pipeline": [{"$sort": {"timestamp": -1}}, {"$limit": 1}],
                        "as": "latest",
                    }
                },
                {"$set": {"activity": {"$ifNull": [{"$arrayElemAt": ["$latest.timestamp", 0]}, "$created_datetime"]}}},
                {"$sort": {"activity": -1, "thread_id": 1}},
                {"$skip": (page - 1) * 20},
                {"$limit": 20},
            ]
        )
        return [self.summary(row, user) for row in rows], self.threads.count_documents(query)

    def send(self, thread, caller, body, trace_id):
        key = {"sender_id": caller.sub, "client_message_id": body.client_message_id}
        existing = self.messages.find_one(key) if body.client_message_id else None
        if existing is None:
            # Millisecond-unique per thread, including across processes, so timestamp-only pagination loses no ties.
            clock = self.threads.find_one_and_update(
                {"thread_id": thread["thread_id"]},
                [{"$set": {"message_clock": {"$max": ["$$NOW", {"$add": [{"$ifNull": ["$message_clock", "$$NOW"]}, 1]}]}}}],
                return_document=ReturnDocument.AFTER,
            )["message_clock"]
            message_id = f"message-{uuid4()}"
            receiver = next(p["user_id"] for p in thread["participants"] if p["user_id"] != caller.sub)
            envelope = make_envelope(
                "message.sent",
                "message",
                message_id,
                {
                    "message_id": message_id,
                    "thread_id": thread["thread_id"],
                    "sender_id": caller.sub,
                    "receiver_id": receiver,
                    "sender_role": caller.role,
                    "property_id": thread.get("property_id"),
                },
                actor_id=caller.sub,
                idempotency_key=message_id,
                trace_id=trace_id,
                timestamp=clock.isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            )
            validate_envelope(envelope, "message.sent")
            document = {
                "message_id": message_id,
                "thread_id": thread["thread_id"],
                "sender_id": caller.sub,
                "receiver_id": receiver,
                "timestamp": clock,
                "message_text": body.message_text,
                "delivery_status": "SENT",
                "event": envelope,
                "published": False,
            }
            if body.client_message_id:
                document["client_message_id"] = body.client_message_id
            try:
                self.messages.insert_one(document)
                return public_message(document), False
            except DuplicateKeyError:
                existing = self.messages.find_one(key) if body.client_message_id else None
                if existing is None:
                    raise
        if existing["thread_id"] != body.thread_id or existing["message_text"] != body.message_text:
            raise ApiError.conflict(ErrorCode.IDEMPOTENCY_KEY_REUSED, "Message ID was already used for different content")
        return public_message(existing), True

    def list_messages(self, caller, body):
        query = {"thread_id": body.thread_id}
        if body.before:
            query["timestamp"] = {"$lt": body.before}
        rows = list(self.messages.find(query).sort("timestamp", -1).limit(body.limit))
        received = [row["message_id"] for row in rows if row["receiver_id"] == caller.sub]
        if received:
            self.messages.update_many(
                {"message_id": {"$in": received}, "receiver_id": caller.sub}, {"$set": {"delivery_status": "READ"}}
            )
        for row in rows:
            if row["receiver_id"] == caller.sub:
                row["delivery_status"] = "READ"
        return [public_message(row) for row in reversed(rows)]
