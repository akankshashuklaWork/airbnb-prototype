"""The property presence protocol must remain independent of own-user messages."""

import time

import pytest
from app.main import Settings, create_gateway_app
from fastapi.testclient import TestClient
from test_gateway import SECRET, event, subscribe, token


class PresenceStore:
    def __init__(self):
        self.members = {}
        self.failed = False

    async def update(self, property_id, *, user=None, connection_id=None, action="count"):
        if self.failed:
            raise ConnectionError("Redis is unavailable")
        members = self.members.setdefault(property_id, {})
        if action == "join":
            members[connection_id] = user
        if action == "leave":
            members.pop(connection_id, None)
        return len(set(members.values()))

    async def close(self):
        pass


@pytest.fixture
def presence_client():
    store = PresenceStore()
    app = create_gateway_app(settings=Settings(jwt_secret=SECRET), start_consumer=False, presence_store=store)
    with TestClient(app) as client:
        yield client, store


def join(socket, property_id="property-one"):
    socket.send_json({"action": "presence_join", "property_id": property_id})


def expect_count(socket, count, property_id="property-one"):
    # The scheduler can already have queued a previous valid snapshot.
    for _ in range(20):
        frame = socket.receive_json()
        assert frame["type"] == "presence", frame
        if frame["channel"] != "property:" + property_id:
            continue
        if frame["data"]["count"] == count:
            assert set(frame) == {"type", "channel", "data"}
            return
    pytest.fail(f"Did not receive count {count}")


def guest_token(name="one", **kwargs):
    return token("guest-" + name, "guest", **kwargs)


def test_distinct_guests_tabs_heartbeats_leave_and_disconnect(presence_client):
    client, store = presence_client
    with client.websocket_connect("/ws?token=" + guest_token()) as first:
        join(first)
        expect_count(first, 1)
        with client.websocket_connect("/ws?token=" + guest_token()) as second_tab:
            join(second_tab)
            expect_count(second_tab, 1)
            join(second_tab)
            expect_count(second_tab, 1)
            assert len(store.members["property-one"]) == 2
            with client.websocket_connect("/ws?token=" + guest_token("two")) as other:
                join(other)
                expect_count(other, 2)
                expect_count(first, 2)
                second_tab.send_json({"action": "presence_leave", "property_id": "property-one"})
                second_tab.send_json({"action": "ping"})
                # Join snapshots may precede the pong; leave must stop further presence snapshots.
                while second_tab.receive_json()["type"] != "pong":
                    pass
                expect_count(first, 2)
                assert len(store.members["property-one"]) == 2
            expect_count(first, 1)
        assert len(store.members["property-one"]) == 1
    assert not store.members["property-one"]


def test_property_subscribe_switch_and_unsubscribe(presence_client):
    client, store = presence_client
    with client.websocket_connect("/ws?token=" + guest_token()) as viewer:
        viewer.send_json({"action": "subscribe", "channel": "property:property-one"})
        expect_count(viewer, 0)
        join(viewer)
        expect_count(viewer, 1)
        join(viewer, "property-two")
        expect_count(viewer, 1, "property-two")
        assert not store.members["property-one"]
        viewer.send_json({"action": "presence_leave", "property_id": "property-one"})
        viewer.send_json({"action": "unsubscribe", "channel": "property:property-two"})
        viewer.send_json({"action": "ping"})
        while viewer.receive_json()["type"] != "pong":
            pass
        assert not store.members["property-two"]


def test_redis_failure_hides_presence_and_preserves_messages_and_recovery(presence_client):
    client, store = presence_client
    with client.websocket_connect("/ws?token=" + token()) as host:
        subscribe(host)
        host.send_json({"action": "subscribe", "channel": "property:property-one"})
        expect_count(host, 0)
        store.failed = True
        started = time.monotonic()
        assert host.receive_json() == {
            "type": "error", "channel": "property:property-one", "code": "PRESENCE_UNAVAILABLE",
            "message": "Viewer count is temporarily unavailable",
        }
        assert time.monotonic() - started < 2
        assert client.get("/ready").status_code == 200
        client.portal.call(client.app.state.hub.publish, event())
        assert host.receive_json()["type"] == "message.new"
        store.failed = False
        expect_count(host, 0)


@pytest.mark.parametrize("property_id", [None, {}, [], "", "x" * 129, "bad/key", "bad\nkey"])
def test_invalid_presence_identifiers_are_recoverable(presence_client, property_id):
    client, store = presence_client
    with client.websocket_connect("/ws?token=" + guest_token()) as viewer:
        join(viewer, property_id)
        assert viewer.receive_json()["type"] == "error"
        assert not store.members
        join(viewer)
        expect_count(viewer, 1)


def test_host_can_watch_but_does_not_count_as_guest(presence_client):
    client, store = presence_client
    with client.websocket_connect("/ws?token=" + token()) as host:
        join(host)
        assert host.receive_json()["code"] == "PRESENCE_FORBIDDEN"
        assert not store.members
        host.send_json({"action": "subscribe", "channel": "property:property-one"})
        expect_count(host, 0)


def test_expired_socket_removes_its_membership(presence_client):
    from starlette.websockets import WebSocketDisconnect

    client, store = presence_client
    with client.websocket_connect("/ws?token=" + guest_token(expiry=time.time() + 1.5)) as viewer:
        join(viewer)
        expect_count(viewer, 1)
        with pytest.raises(WebSocketDisconnect) as closed:
            while True:
                viewer.receive_json()
        assert closed.value.code == 4401
    assert not store.members["property-one"]


def test_presence_switch_and_leave_preserve_all_availability_subscriptions(presence_client):
    from app.main import MAX_PROPERTY_CHANNELS
    from test_live_booking import availability

    client, store = presence_client
    with client.websocket_connect("/ws?token=" + guest_token()) as viewer:
        for n in range(MAX_PROPERTY_CHANNELS):
            viewer.send_json({"action": "subscribe", "channel": f"property:place-{n}"})
            expect_count(viewer, 0, f"place-{n}")
        join(viewer, "place-0")
        expect_count(viewer, 1, "place-0")
        join(viewer, "place-1")
        expect_count(viewer, 1, "place-1")
        viewer.send_json({"action": "presence_leave", "property_id": "place-1"})
        viewer.send_json({"action": "subscribe", "channel": "property:too-many"})
        while (frame := viewer.receive_json())["type"] == "presence":
            pass
        assert frame["type"] == "error" and "At most 20" in frame["message"]
        for property_id in ("place-0", "place-1", "place-19"):
            client.portal.call(client.app.state.hub.publish, availability(property_id))
            while (frame := viewer.receive_json())["type"] == "presence":
                pass
            assert frame["type"] == "availability.changed"
            assert frame["channel"] == "property:" + property_id
        assert not store.members["place-0"] and not store.members["place-1"]
