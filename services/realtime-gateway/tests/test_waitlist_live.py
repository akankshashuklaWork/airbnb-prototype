import asyncio

from app.consumer import TOPICS
from app.hub import Connection, Hub


def event(event_type, payload):
    return {
        "event_type": event_type,
        "trace_id": "trace-waitlist-0001",
        "timestamp": "2026-11-28T00:00:00Z",
        "payload": payload,
    }


def test_offer_and_expiry_are_sent_only_to_the_guest_channel():
    hub = Hub()
    guest = Connection("guest-1", {"user:guest-1"})
    other = Connection("guest-2", {"user:guest-2"})
    hub.connections.update((guest, other))
    asyncio.run(
        hub.publish(
            event(
                "waitlist.offered",
                {
                    "waitlist_id": "waitlist-1",
                    "guest_id": "guest-1",
                    "property_id": "property-1",
                    "check_in": "2099-06-01",
                    "check_out": "2099-06-04",
                    "offer_expires_at": "2099-05-01T00:15:00Z",
                },
            )
        )
    )
    offer = guest.queue.get_nowait()
    assert offer["type"] == "waitlist.offer"
    assert offer["channel"] == "user:guest-1"
    assert offer["data"]["waitlist_id"] == "waitlist-1"
    assert other.queue.empty()
    asyncio.run(
        hub.publish(
            event(
                "waitlist.expired",
                {
                    "waitlist_id": "waitlist-1",
                    "guest_id": "guest-1",
                    "property_id": "property-1",
                    "reason": "OFFER_TIMEOUT",
                },
            )
        )
    )
    assert guest.queue.get_nowait()["type"] == "waitlist.expired"
    assert other.queue.empty()


def test_gateway_consumer_includes_waitlist_offer_events():
    assert "waitlist.offered" in TOPICS
    assert "waitlist.expired" in TOPICS
