"""At-least-once publication; an acknowledgement changes only its exact event slot."""

from event_contracts import validate_envelope


class Relay:
    def __init__(self, store, producer):
        self.store, self.producer = store, producer

    def run_once(self):
        count = 0
        pending = {"$or": [{f"outbox.{slot}.published": False} for slot in ("created", "responded")]}
        projection = {"_id": 0, "review_id": 1, "outbox": 1}
        for review in self.store.reviews.find(pending, projection).sort("created_datetime", 1).limit(100):
            for slot in ("created", "responded"):
                item = review.get("outbox", {}).get(slot)
                if not item or item["published"]:
                    continue
                event, topic = item["event"], f"review.{slot}"
                validate_envelope(event, topic)
                self.producer.publish(topic, event)
                self.producer.flush(2)
                self.store.reviews.update_one(
                    {"review_id": review["review_id"], f"outbox.{slot}.event.idempotency_key": event["idempotency_key"]},
                    {"$set": {f"outbox.{slot}.published": True}},
                )
                count += 1
        return count
