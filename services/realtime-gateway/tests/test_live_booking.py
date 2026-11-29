"""US-23: live booking status and live availability (api-specification 9.1).

booking.* events become `booking.status` for the guest and the host; availability.updated becomes `availability.changed` for
everyone watching that property. Frames carry ids and statuses only, and only the right people get them.
"""

import json
import threading
import time
from contextlib import ExitStack

import jwt
import pytest
from app.consumer import TOPICS, processor_for
from app.main import MAX_PROPERTY_CHANNELS, Settings, create_gateway_app
from event_contracts import make_envelope, validate_envelope
from fastapi.testclient import TestClient
from test_presence import PresenceStore

SECRET = "test-gateway-secret-at-least-32-bytes"
CHECK = {"check_in": "2030-05-10", "check_out": "2030-05-13"}


def token(sub, role):
    return jwt.encode({"sub": sub, "role": role, "exp": time.time() + 60}, SECRET, algorithm="HS256")


@pytest.fixture
def client():
    app = create_gateway_app(settings=Settings(jwt_secret=SECRET), start_consumer=False, presence_store=PresenceStore())
    # ExitStack is entered after the client, so it exits FIRST: every socket is closed before the client shuts down
    with TestClient(app) as client, ExitStack() as sockets:
        client.sockets = sockets
        yield client


def join(client, user, role, *channels):
    """A connected socket subscribed to `channels` (the user's own channel when none are given)."""
    socket = client.sockets.enter_context(client.websocket_connect("/ws?token=" + token(user, role)))
    for channel in channels or ("user:" + user,):
        socket.send_json({"action": "subscribe", "channel": channel})
    socket.send_json({"action": "ping"})
    replies = []
    while (reply := socket.receive_json())["type"] != "pong":
        if reply["type"] != "presence":
            replies.append(reply)
    socket.replies = replies
    return socket


def quiet(socket):
    """Nothing was pushed to this socket: the next thing it hears is its own pong."""
    socket.send_json({"action": "ping"})
    return next_live_frame(socket)["type"] == "pong"


def booking(topic, **over):
    payloads = {
        "booking.pending": {
            "reservation_id": "res-1",
            "property_id": "prop-1",
            "guest_id": "guest-1",
            "host_id": "host-1",
            **CHECK,
            "guest_count": 2,
            "price_breakdown": {"total": 431},
            "status": "PENDING",
        },
        "booking.rejected": {
            "reservation_id": "res-1",
            "property_id": "prop-1",
            "guest_id": "guest-1",
            **CHECK,
            "reason_code": "DATES_UNAVAILABLE",
            "reason": "These nights are taken",
        },
        "booking.approved": {
            "reservation_id": "res-1",
            "property_id": "prop-1",
            "host_id": "host-1",
            "guest_id": "guest-1",
            **CHECK,
            "guest_count": 2,
            "total": 431,
            "nights": 3,
            "city": "San Jose",
            "instant_book": False,
            "approved_by": "host-1",
        },
        "booking.declined": {
            "reservation_id": "res-1",
            "property_id": "prop-1",
            "guest_id": "guest-1",
            "host_id": "host-1",
            **CHECK,
            "reason_code": "HOST_DECLINED",
            "reason": "I am repainting that week, so sorry",
        },
        "booking.cancelled": {
            "reservation_id": "res-1",
            "property_id": "prop-1",
            "guest_id": "guest-1",
            "host_id": "host-1",
            **CHECK,
            "previous_status": "CONFIRMED",
            "cancelled_by": "host",
            "cancellation_reason": "Burst pipe",
            "nights_released": True,
        },
    }
    rid = over.get("reservation_id", "res-1")  # distinct ids give distinct idempotency keys (a repeated key is a duplicate)
    envelope = make_envelope(
        topic, "reservation", rid, {**payloads[topic], **over}, actor_id="host-1", idempotency_key=f"{topic}-{rid}"
    )
    validate_envelope(envelope, topic)
    return envelope


def availability(property_id="prop-1", **over):
    payload = {
        "property_id": property_id,
        "city": "San Jose",
        "action": "RESERVE",
        "start_date": "2030-05-10",
        "end_date": "2030-05-13",
        "availability_version": 7,
        "reservation_id": "res-secret",
        "source": "RESERVATION",
        **over,
    }
    envelope = make_envelope(
        "availability.updated", "property", property_id, payload, actor_id="host-1", idempotency_key="availability-7"
    )
    validate_envelope(envelope, "availability.updated")
    return envelope


def next_live_frame(socket):
    # Presence snapshots share property channels; these assertions concern US-23 pushes.
    while (frame := socket.receive_json())["type"] == "presence":
        pass
    return frame


def heard(socket):
    """The next push. A missing push fails the test after 3 s instead of hanging it (and CI) forever."""
    box = []
    waiting = threading.Thread(target=lambda: box.append(next_live_frame(socket)), daemon=True)
    waiting.start()
    waiting.join(3)
    assert box, "expected a push, but nothing arrived within 3 seconds"
    return box[0]


def publish(client, envelope):
    client.portal.call(client.app.state.hub.publish, envelope)


# ---------------------------------------------------------------------------------------------------------------- booking
def test_a_booking_event_reaches_the_guest_and_the_host_and_nobody_else(client):
    guest, host, stranger = (
        join(client, "guest-1", "guest"),
        join(client, "host-1", "host"),
        join(client, "guest-2", "guest"),
    )
    envelope = booking("booking.pending")
    publish(client, envelope)
    for socket, who in ((guest, "guest-1"), (host, "host-1")):
        frame = heard(socket)
        assert frame["type"] == "booking.status" and frame["channel"] == "user:" + who
        assert frame["data"] == {"reservation_id": "res-1", "property_id": "prop-1", "status": "PENDING"}
        assert frame["event_type"] == "booking.pending"
        assert (
            frame["event_ts"] == envelope["timestamp"] and frame["server_ts"] and frame["trace_id"]
        )  # latency is measurable
    assert quiet(stranger)


@pytest.mark.parametrize(
    ("topic", "status"),
    [
        ("booking.pending", "PENDING"),
        ("booking.approved", "CONFIRMED"),
        ("booking.declined", "DECLINED"),
        ("booking.rejected", "REJECTED"),
        ("booking.cancelled", "CANCELLED"),
    ],
)
def test_each_booking_event_means_one_status(client, topic, status):
    guest = join(client, "guest-1", "guest")
    publish(client, booking(topic))
    frame = heard(guest)
    assert frame["type"] == "booking.status" and frame["data"]["status"] == status
    assert frame["data"]["reservation_id"] == "res-1"


def test_a_rejection_goes_to_the_guest_only_and_carries_a_code_not_the_free_text(client):
    guest, host = join(client, "guest-1", "guest"), join(client, "host-1", "host")
    publish(client, booking("booking.rejected"))
    frame = heard(guest)
    assert frame["data"]["status"] == "REJECTED" and frame["data"]["reason_code"] == "DATES_UNAVAILABLE"
    assert "reason" not in frame["data"] and "These nights are taken" not in json.dumps(frame)
    assert quiet(host)  # the host never saw this request


def test_a_decline_carries_the_code_but_never_the_hosts_own_words(client):
    guest = join(client, "guest-1", "guest")
    publish(client, booking("booking.declined"))
    frame = heard(guest)
    assert frame["data"]["reason_code"] == "HOST_DECLINED" and "repainting" not in json.dumps(frame)


def test_a_cancellation_does_not_leak_the_reason_either(client):
    host = join(client, "host-1", "host")
    publish(client, booking("booking.cancelled"))
    assert "Burst pipe" not in json.dumps(heard(host))


def test_a_user_who_is_both_listed_twice_gets_one_push(client):
    """guest_id and host_id are different people, but a repeated id must never double-deliver."""
    guest = join(client, "guest-1", "guest")
    publish(client, booking("booking.pending", host_id="guest-1"))
    assert heard(guest)["type"] == "booking.status"
    assert quiet(guest)


# ------------------------------------------------------------------------------------------------------------ availability
def test_availability_reaches_everyone_watching_that_property_without_the_reservation(client):
    watcher, other_property, not_watching = (
        join(client, "guest-1", "guest", "property:prop-1"),
        join(client, "guest-2", "guest", "property:prop-2"),
        join(client, "guest-3", "guest"),
    )
    envelope = availability()
    publish(client, envelope)
    frame = heard(watcher)
    assert frame["type"] == "availability.changed" and frame["channel"] == "property:prop-1"
    assert frame["data"] == {
        "start_date": "2030-05-10",
        "end_date": "2030-05-13",
        "action": "RESERVE",
        "availability_version": 7,
    }
    assert frame["event_ts"] == envelope["timestamp"] and frame["server_ts"]
    assert "res-secret" not in json.dumps(frame) and "San Jose" not in json.dumps(frame)  # no reservation id, no extras
    assert quiet(other_property) and quiet(not_watching)


def test_a_host_block_and_a_release_are_pushed_the_same_way(client):
    watcher = join(client, "guest-1", "guest", "property:prop-1")
    publish(client, availability(action="BLOCK", source="HOST", availability_version=8))
    publish(client, availability(action="RELEASE", availability_version=9))
    assert [heard(watcher)["data"]["action"] for _ in range(2)] == ["BLOCK", "RELEASE"]


# -------------------------------------------------------------------------------------------------------------- channels
def test_property_channels_are_open_to_any_signed_in_user_but_another_users_channel_is_not(client):
    socket = join(client, "host-9", "host", "property:prop-1", "user:guest-1", "user:host-9")
    assert [reply["type"] for reply in socket.replies] == ["error"]  # only the other user's channel was refused
    publish(client, availability())
    assert heard(socket)["type"] == "availability.changed"
    publish(client, booking("booking.pending"))  # guest-1's booking: a host who is neither party hears nothing
    assert quiet(socket)


@pytest.mark.parametrize(
    "channel", ["property:", "property:a b", "property:x/y", "property:" + "p" * 129, "room:1", "", None, 5]
)
def test_badly_formed_channels_are_refused(client, channel):
    socket = join(client, "guest-1", "guest", channel)
    assert [reply["type"] for reply in socket.replies] == ["error"]


def test_one_connection_may_watch_only_a_limited_number_of_properties(client):
    channels = [f"property:prop-{n}" for n in range(MAX_PROPERTY_CHANNELS + 1)]
    socket = join(client, "guest-1", "guest", *channels)
    assert len(socket.replies) == 1 and socket.replies[0]["type"] == "error"
    publish(client, availability("prop-0"))  # the first ones were accepted
    assert heard(socket)["type"] == "availability.changed"
    publish(client, availability(f"prop-{MAX_PROPERTY_CHANNELS}"))  # the one over the limit was not
    assert quiet(socket)


def test_watching_the_same_property_twice_does_not_count_twice_or_double_deliver(client):
    socket = join(client, "guest-1", "guest", *(["property:prop-1"] * (MAX_PROPERTY_CHANNELS + 5)))
    assert socket.replies == []
    publish(client, availability())
    assert heard(socket)["type"] == "availability.changed"
    assert quiet(socket)


def test_unsubscribing_stops_the_pushes(client):
    socket = join(client, "guest-1", "guest", "property:prop-1")
    socket.send_json({"action": "unsubscribe", "channel": "property:prop-1"})
    publish(client, availability())
    assert quiet(socket)


# -------------------------------------------------------------------------------------------------------------- consumer
def test_the_gateway_consumes_every_topic_it_pushes():
    assert set(TOPICS) == {
        "message.sent",
        "booking.pending",
        "booking.rejected",
        "booking.approved",
        "booking.declined",
        "booking.cancelled",
        "availability.updated",
        "waitlist.offered",
        "waitlist.expired",
    }


class Record:
    def __init__(self, topic, value, offset=1):
        self._topic, self._value, self._offset = topic, value, offset

    def value(self):
        return self._value

    def topic(self):
        return self._topic

    def partition(self):
        return 0

    def offset(self):
        return self._offset


@pytest.mark.parametrize("topic", [t for t in TOPICS if t.startswith("booking.")] + ["availability.updated"])
def test_the_consumer_accepts_each_valid_event_once_and_dead_letters_a_broken_one(topic):
    handled, dead = [], []

    class Producer:
        def publish(self, dlq_topic, envelope, *, flush):
            dead.append(dlq_topic)

    processor = processor_for("realtime-gw-test", lambda envelope, record: handled.append(envelope), Producer())
    envelope = availability() if topic == "availability.updated" else booking(topic)
    good = Record(topic, json.dumps(envelope).encode())
    assert processor.process(good) == "PROCESSED"
    assert processor.process(good) == "DUPLICATE_SKIPPED" and len(handled) == 1  # a redelivery pushes nothing twice

    broken = json.loads(json.dumps(envelope))
    broken["idempotency_key"] = broken["idempotency_key"] + "-b"
    del broken["payload"]["property_id"]  # a field every one of these events must have
    assert processor.process(Record(topic, json.dumps(broken).encode(), offset=2)) == "DLQ"
    assert dead == [topic + ".dlq"] and len(handled) == 1
