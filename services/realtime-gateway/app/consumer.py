"""Per-instance Kafka fan-out, with validated input, bounded duplicate memory and manual commits."""

import asyncio
import logging
from collections import OrderedDict
from uuid import uuid4

from platform_kit import ConsumerRunner, MessageProcessor, ValidatingProducer

log = logging.getLogger(__name__)

# Everything the gateway pushes (hub.py). Add a topic here and a branch in Hub.publish to push something new.
TOPICS = [
    "message.sent",
    "booking.pending", "booking.rejected", "booking.approved", "booking.declined", "booking.cancelled",
    "availability.updated", "waitlist.offered", "waitlist.expired",
]


class NotificationReceipts:
    """Ephemeral fan-out has no business writes. Reconnect reads durable REST state after a restart."""

    def __init__(self):
        self.keys = OrderedDict()

    def is_done(self, group, key):
        return key in self.keys

    def mark_done(self, group, key, trace_id):
        self.keys[key] = None
        if len(self.keys) > 10000:
            self.keys.popitem(last=False)


def processor_for(group, handler, producer):
    return MessageProcessor(
        group_id=group,
        service_name="realtime-gateway",
        handler=handler,
        dedupe=NotificationReceipts(),
        dlq_publisher=lambda topic, envelope: producer.publish(topic, envelope, flush=True),
    )


def consume(settings, hub, loop, stop):
    group = "realtime-gw-" + str(uuid4())
    producer = ValidatingProducer(settings.kafka_bootstrap, "realtime-gateway")

    def handle(event, _message):
        asyncio.run_coroutine_threadsafe(hub.publish(event), loop).result(timeout=5)

    processor = processor_for(group, handle, producer)
    while not stop.is_set():
        runner = None
        try:
            runner = ConsumerRunner(
                settings.kafka_bootstrap, group, TOPICS, processor, auto_offset_reset="latest", poll_timeout=0.2
            )
            runner.wait_for_assignment(timeout=10)
            loop.call_soon_threadsafe(setattr, hub, "ready", True)
            runner.run(stop.is_set)
        except Exception as exc:
            log.warning("Live message delivery interrupted: %s", type(exc).__name__)
            asyncio.run_coroutine_threadsafe(hub.unavailable(), loop).result(timeout=5)
        finally:
            if runner:
                runner.close()
        stop.wait(1)
