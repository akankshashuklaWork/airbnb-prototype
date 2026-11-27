import time

import jwt
import pytest
from app.main import Settings, create_gateway_app
from event_contracts import make_envelope
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

SECRET = "test-gateway-secret-at-least-32-bytes"


def token(sub="host-one", role="host", expiry=None):
    return jwt.encode({"sub": sub, "role": role, "exp": expiry or time.time() + 60}, SECRET, algorithm="HS256")


@pytest.fixture
def client():
    app = create_gateway_app(settings=Settings(jwt_secret=SECRET), start_consumer=False)
    with TestClient(app) as client:
        yield client


def subscribe(ws, user="host-one"):
    ws.send_json({"action": "subscribe", "channel": "user:" + user})
    ws.send_json({"action": "ping"})
    assert ws.receive_json()["type"] == "pong"


def event():
    return make_envelope(
        "message.sent",
        "message",
        "message-one",
        {
            "message_id": "message-one",
            "thread_id": "thread-one",
            "sender_id": "guest-one",
            "receiver_id": "host-one",
            "sender_role": "guest",
            "property_id": None,
        },
        actor_id="guest-one",
        idempotency_key="message-one",
    )


def test_private_message_push_contains_ids_and_measurable_timestamps(client):
    with client.websocket_connect("/ws?token=" + token()) as receiver:
        subscribe(receiver)
        envelope = event()
        client.portal.call(client.app.state.hub.publish, envelope)
        frame = receiver.receive_json()
        assert frame["type"] == "message.new"
        assert frame["channel"] == "user:host-one"
        assert frame["data"]["thread_id"] == "thread-one"
        assert frame["event_ts"] == envelope["timestamp"]
        assert frame["server_ts"] and frame["trace_id"]
        assert "message_text" not in frame["data"]


@pytest.mark.parametrize("access", ["broken", token(role="service"), token(sub="guest-one", role="host"), token(expiry=1)])
def test_invalid_identity_cannot_connect(client, access):
    with pytest.raises(WebSocketDisconnect) as denied:
        with client.websocket_connect("/ws?token=" + access) as socket:
            socket.send_json({"action": "ping"})
            socket.receive_json()
    assert denied.value.code == 4401


def test_other_users_channel_and_unsubscribe_never_leak_a_push(client):
    with client.websocket_connect("/ws?token=" + token("host-stranger")) as stranger:
        stranger.send_json({"action": "subscribe", "channel": "user:host-one"})
        stranger.send_json({"action": "ping"})
        assert stranger.receive_json()["type"] == "error"
        assert stranger.receive_json()["type"] == "pong"
        subscribe(stranger, "host-stranger")
        client.portal.call(client.app.state.hub.publish, event())
        stranger.send_json({"action": "ping"})
        assert stranger.receive_json()["type"] == "pong"
    with client.websocket_connect("/ws?token=" + token()) as receiver:
        subscribe(receiver)
        receiver.send_json({"action": "unsubscribe", "channel": "user:host-one"})
        receiver.send_json({"action": "ping"})
        assert receiver.receive_json()["type"] == "pong"
        client.portal.call(client.app.state.hub.publish, event())
        receiver.send_json({"action": "ping"})
        assert receiver.receive_json()["type"] == "pong"


def test_socket_closes_when_login_expires(client):
    with client.websocket_connect("/ws?token=" + token(expiry=time.time() + 1.1)) as socket:
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code == 4401


def test_bad_frame_can_be_corrected_without_reconnecting(client):
    with client.websocket_connect("/ws?token=" + token()) as socket:
        socket.send_text("not-json")
        assert socket.receive_json()["type"] == "error"
        socket.send_json([])
        assert socket.receive_json()["type"] == "error"
        subscribe(socket)


def test_cross_origin_socket_is_refused(client):
    with pytest.raises(WebSocketDisconnect) as closed:
        with client.websocket_connect("/ws?token=" + token(), headers={"origin": "https://untrusted.example"}) as socket:
            socket.send_json({"action": "ping"})
            socket.receive_json()
    assert closed.value.code == 4403


def test_valid_message_without_optional_property_context_is_delivered(client):
    envelope = event()
    del envelope["payload"]["property_id"]
    with client.websocket_connect("/ws?token=" + token()) as receiver:
        subscribe(receiver)
        client.portal.call(client.app.state.hub.publish, envelope)
        assert receiver.receive_json()["data"]["property_id"] is None


def test_consumer_validates_deduplicates_and_dead_letters():
    import json

    from app.consumer import processor_for
    from event_contracts import validate_envelope

    handled, dead = [], []

    class Producer:
        def publish(self, topic, envelope, *, flush):
            assert flush
            validate_envelope(envelope, topic)
            dead.append((topic, envelope))

    class Record:
        def __init__(self, value):
            self.raw = value

        def value(self):
            return self.raw

        def topic(self):
            return "message.sent"

        def partition(self):
            return 0

        def offset(self):
            return 10

    processor = processor_for("realtime-gw-test", lambda envelope, record: handled.append(envelope), Producer())
    record = Record(json.dumps(event()).encode())
    assert processor.process(record) == "PROCESSED"
    assert processor.process(record) == "DUPLICATE_SKIPPED"
    assert len(handled) == 1
    assert processor.process(Record(b'{"bad":"event"}')) == "DLQ"
    assert len(handled) == 1 and dead[0][0] == "message.sent.dlq"


def test_gateway_interruption_closes_socket_for_rest_catchup(client):
    with client.websocket_connect("/ws?token=" + token()) as receiver:
        subscribe(receiver)
        client.portal.call(client.app.state.hub.unavailable)
        with pytest.raises(WebSocketDisconnect) as closed:
            receiver.receive_json()
        assert closed.value.code == 1013
    assert client.get("/ready").status_code == 503


def test_binary_frame_is_rejected_without_breaking_subscription(client):
    with client.websocket_connect("/ws?token=" + token()) as socket:
        socket.send_bytes(b"not a JSON text frame")
        assert socket.receive_json()["type"] == "error"
        subscribe(socket)
