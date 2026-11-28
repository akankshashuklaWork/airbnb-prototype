"""At-least-once publication from the durable message document; duplicates retain the event key."""

import logging

from event_contracts import validate_envelope

log = logging.getLogger(__name__)


class Relay:
    def __init__(self, store, producer):
        self.store, self.producer = store, producer

    def run_once(self):
        count = 0
        for message in self.store.messages.find({"published": False}).sort("timestamp", 1).limit(100):
            event = message["event"]
            validate_envelope(event, "message.sent")
            self.producer.publish("message.sent", event)
            self.producer.flush(2)
            # Never replace the document: a receiver may have marked it READ while Kafka was unavailable.
            self.store.messages.update_one({"message_id": message["message_id"]}, {"$set": {"published": True}})
            count += 1
        return count
