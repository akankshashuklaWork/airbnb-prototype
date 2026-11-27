import pytest
from app.store import MongoStore
from helpers import auth, open_thread, send


def test_guest_host_round_trip_and_private_access(api):
    client, store = api
    opened = client.post("/threads/open", json={"participant_id": "host-one", "property_id": "property-one"}, headers=auth())
    assert opened.status_code == 201
    thread = opened.json()["data"]["thread_id"]
    replay = client.post(
        "/threads/open",
        json={"participant_id": "guest-one", "property_id": "property-one"},
        headers=auth("host-one", "host"),
    )
    assert replay.status_code == 200
    assert replay.json()["data"]["thread_id"] == thread
    sent = client.post(
        "/messages/send",
        json={"thread_id": thread, "message_text": "Hello", "client_message_id": "send-one"},
        headers=auth(),
    )
    assert sent.status_code == 201
    message = sent.json()["data"]
    assert message["sender_id"] == "guest-one" and message["receiver_id"] == "host-one"
    assert message["delivery_status"] == "SENT"
    assert "event" not in message and "_id" not in message
    denied = client.post("/messages/list", json={"thread_id": thread}, headers=auth("guest-stranger"))
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "NOT_A_PARTICIPANT"
    unread = client.post("/threads/get", json={"thread_id": thread}, headers=auth("host-one", "host"))
    assert unread.json()["data"]["unread_count"] == 1
    received = client.post("/messages/list", json={"thread_id": thread}, headers=auth("host-one", "host"))
    assert received.json()["data"][0]["delivery_status"] == "READ"
    assert store.messages.count_documents({}) == 1


def test_retry_is_deduplicated_and_changed_content_conflicts(api):
    client, store = api
    thread = open_thread(client)
    first = send(client, thread)
    again = send(client, thread)
    assert first.json()["data"] == again.json()["data"]
    assert again.headers["Idempotent-Replay"] == "true"
    assert send(client, thread, "Different").status_code == 409
    second = open_thread(client, property_id="property-two")
    assert send(client, second).status_code == 409
    assert store.messages.count_documents({}) == 1


def test_concurrent_open_and_send_use_database_uniqueness(api):
    from concurrent.futures import ThreadPoolExecutor

    client, store = api
    with ThreadPoolExecutor(max_workers=8) as pool:
        threads = list(pool.map(lambda _: open_thread(client, property_id="property-one"), range(16)))
        receipts = list(pool.map(lambda _: send(client, threads[0]).json()["data"]["message_id"], range(16)))
    assert len(set(threads)) == len(set(receipts)) == 1
    other = open_thread(client, "guest-two", "property-one")
    assert other != threads[0]
    assert store.threads.count_documents({}) == 2
    assert store.messages.count_documents({}) == 1


def test_pagination_and_read_state_only_affect_returned_incoming_messages(api):
    client, store = api
    thread = open_thread(client)
    for index in range(5):
        assert send(client, thread, str(index), str(index)).status_code == 201
    own = send(client, thread, "Host reply", "host-key", "host-one", "host").json()["data"]
    latest = client.post("/messages/list", json={"thread_id": thread, "limit": 3}, headers=auth("host-one", "host")).json()[
        "data"
    ]
    assert [row["message_text"] for row in latest] == ["3", "4", "Host reply"]
    assert [row["delivery_status"] for row in latest] == ["READ", "READ", "SENT"]
    earlier = client.post(
        "/messages/list", json={"thread_id": thread, "before": latest[0]["timestamp"]}, headers=auth("host-one", "host")
    ).json()["data"]
    assert [row["message_text"] for row in earlier] == ["0", "1", "2"]
    assert len({row["timestamp"] for row in latest + earlier}) == 6
    assert store.messages.find_one({"message_id": own["message_id"]})["delivery_status"] == "SENT"
    inbox = client.post("/threads/byUser", json={"user_id": "host-one"}, headers=auth("host-one", "host")).json()
    assert inbox["data"][0]["unread_count"] == 0
    assert inbox["page"] == {"page": 1, "page_size": 20, "total": 1}


def test_inbox_order_and_page_boundaries(api):
    client, _ = api
    threads = [open_thread(client, property_id=f"property-{index}") for index in range(21)]
    send(client, threads[0])
    first = client.post("/threads/byUser", json={"user_id": "guest-one"}, headers=auth()).json()
    second = client.post("/threads/byUser", json={"user_id": "guest-one", "page": 2}, headers=auth()).json()
    assert first["data"][0]["thread_id"] == threads[0]
    assert len(first["data"]) == 20 and len(second["data"]) == 1
    assert len({row["thread_id"] for row in first["data"] + second["data"]}) == 21
    assert first["page"]["total"] == 21


@pytest.mark.parametrize(
    "route,body",
    [
        ("/threads/get", {}),
        ("/messages/list", {}),
        ("/messages/send", {"message_text": "Secret"}),
    ],
)
def test_nonparticipant_cannot_read_or_send(api, route, body):
    client, store = api
    thread = open_thread(client)
    denied = client.post(route, json={"thread_id": thread, **body}, headers=auth("guest-outsider"))
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "NOT_A_PARTICIPANT"
    assert store.messages.count_documents({}) == 0


@pytest.mark.parametrize(
    "headers,status,user",
    [
        ({}, 401, "guest-one"),
        ({"Authorization": "Bearer broken"}, 401, "guest-one"),
        (auth("service-one", "service"), 403, "service-one"),
        (auth("host-one", "guest"), 403, "host-one"),
    ],
)
def test_authentication(api, headers, status, user):
    response = api[0].post("/threads/byUser", json={"user_id": user}, headers=headers)
    assert response.status_code == status
    assert response.headers["X-Trace-Id"] == response.json()["error"]["trace_id"]


def test_self_only_inbox_and_opposite_roles(api):
    client, _ = api
    assert client.post("/threads/byUser", json={"user_id": "guest-other"}, headers=auth()).status_code == 403
    for peer in ("guest-other", "guest-one", "service-one"):
        assert client.post("/threads/open", json={"participant_id": peer}, headers=auth()).status_code == 403
    assert client.post("/threads/get", json={"thread_id": "thread-missing"}, headers=auth()).status_code == 404


@pytest.mark.parametrize(
    "patch", [{"message_text": " "}, {"message_text": "x" * 4001}, {"sender_id": "host-one"}, {"client_message_id": ""}]
)
def test_message_validation(api, patch):
    client, store = api
    thread = open_thread(client)
    response = client.post("/messages/send", json={"thread_id": thread, "message_text": "Hello", **patch}, headers=auth())
    assert response.status_code == 422
    assert store.messages.count_documents({}) == 0


@pytest.mark.parametrize("patch", [{"limit": 0}, {"limit": 51}, {"before": "yesterday"}, {"before": "2026-11-26T10:00:00"}])
def test_message_pagination_validation(api, patch):
    response = api[0].post("/messages/list", json={"thread_id": "thread-one", **patch}, headers=auth())
    assert response.status_code == 422


def test_sender_does_not_mark_outgoing_messages_read(api):
    client, _ = api
    thread = open_thread(client)
    send(client, thread)
    messages = client.post("/messages/list", json={"thread_id": thread}, headers=auth()).json()["data"]
    assert messages[0]["delivery_status"] == "SENT"


def test_database_outage_returns_safe_error(api, monkeypatch):
    from pymongo.errors import AutoReconnect

    client, store = api

    def unavailable(*args, **kwargs):
        raise AutoReconnect("private database diagnostics")

    monkeypatch.setattr(store.threads, "find_one", unavailable)
    response = client.post("/threads/get", json={"thread_id": "thread-one"}, headers=auth())
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert "private" not in response.text


def test_outbox_survives_broker_failure_and_restart_without_overwriting_read(api):
    from app.relay import Relay

    client, store = api
    thread = open_thread(client)
    send(client, thread)
    published = []

    class Producer:
        fails = True

        def publish(self, topic, event):
            published.append((topic, event))

        def flush(self, timeout):
            if self.fails:
                raise RuntimeError("broker unavailable")

    producer = Producer()
    with pytest.raises(RuntimeError):
        Relay(store, producer).run_once()
    assert store.messages.find_one({})["published"] is False
    client.post("/messages/list", json={"thread_id": thread}, headers=auth("host-one", "host"))
    producer.fails = False
    assert Relay(MongoStore(store.database), producer).run_once() == 1
    assert published[0] == published[1]
    assert published[0][1]["trace_id"].startswith("trace-")
    assert "message_text" not in published[0][1]["payload"]
    assert store.messages.find_one({})["delivery_status"] == "READ"
    assert Relay(store, producer).run_once() == 0


def test_legacy_index_reproduction_and_migration(database):
    from app.migrate import migrate
    from app.store import LEGACY_INDEX
    from pymongo.errors import DuplicateKeyError

    collection = database.threads
    collection.create_index(
        [("property_id", 1), ("participants.user_id", 1)],
        unique=True,
        partialFilterExpression={"property_id": {"$type": "string"}},
    )
    first = {
        "thread_id": "thread-one",
        "property_id": "property-one",
        "participants": [{"user_id": "guest-one", "role": "guest"}, {"user_id": "host-one", "role": "host"}],
    }
    collection.insert_one(first)
    second = {
        "thread_id": "thread-two",
        "property_id": "property-one",
        "participants": [{"user_id": "guest-two", "role": "guest"}, {"user_id": "host-one", "role": "host"}],
    }
    with pytest.raises(DuplicateKeyError):
        collection.insert_one(dict(second))
    migrate(database)
    migrate(database)
    collection.insert_one({**second, "guest_id": "guest-two", "host_id": "host-one"})
    assert collection.count_documents({}) == 2
    assert LEGACY_INDEX not in collection.index_information()
    with pytest.raises(DuplicateKeyError):
        collection.insert_one({**second, "thread_id": "thread-three", "guest_id": "guest-two", "host_id": "host-one"})


def test_migration_refuses_malformed_existing_threads(database):
    from app.migrate import migrate
    from app.store import LEGACY_INDEX

    database.threads.create_index([("property_id", 1), ("participants.user_id", 1)], unique=True)
    database.threads.insert_one({"thread_id": "thread-bad", "participants": []})
    with pytest.raises(RuntimeError):
        migrate(database)
    assert LEGACY_INDEX in database.threads.index_information()
    assert database.threads.count_documents({}) == 1


def test_only_the_five_contracted_routes_are_exposed(api):
    from api_contract.conformance import compare_routes, load_endpoints

    assert compare_routes(api[0].app, load_endpoints("messaging-service")) == ([], [])
    assert api[0].get("/health").status_code == api[0].get("/ready").status_code == 200


def test_background_relay_publishes_accepted_message(database):
    import time

    from app.main import Settings, create_messaging_app
    from fastapi.testclient import TestClient
    from helpers import Directory

    sent = []

    class Producer:
        def publish(self, topic, event):
            sent.append(event)

        def flush(self, timeout):
            pass

    store = MongoStore(database)
    app = create_messaging_app(
        store=store,
        producer=Producer(),
        directory=Directory(),
        settings=Settings(jwt_secret="test-secret-messaging-with-at-least-32-bytes"),
    )
    with TestClient(app) as client:
        thread = open_thread(client)
        message = send(client, thread).json()["data"]
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline and not store.messages.find_one({})["published"]:
            time.sleep(0.02)
        assert store.messages.find_one({})["published"] is True
        assert sent[0]["payload"]["message_id"] == message["message_id"]
