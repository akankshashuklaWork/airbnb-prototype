"""Real Mongo + Kafka proof. Uses a unique consumer group; never deletes existing topic data."""

import json
import os
import time
from uuid import uuid4

import pytest
from app.relay import Relay
from confluent_kafka import Consumer
from confluent_kafka.admin import AdminClient
from event_contracts import validate_envelope
from helpers import open_thread, send
from platform_kit.producer import ValidatingProducer


def test_persisted_message_reaches_real_kafka_with_thread_key(api):
    bootstrap = os.getenv("KAFKA_BOOTSTRAP", "127.0.0.1:9092")
    try:
        metadata = AdminClient({"bootstrap.servers": bootstrap}).list_topics(timeout=3)
    except Exception:
        pytest.skip("Kafka not reachable")
    if "message.sent" not in metadata.topics:
        pytest.skip("Kafka topic message.sent missing")
    client, store = api
    thread = open_thread(client)
    consumer = Consumer(
        {
            "bootstrap.servers": bootstrap,
            "group.id": "us04-test-" + uuid4().hex,
            "auto.offset.reset": "latest",
            "enable.auto.commit": False,
        }
    )
    try:
        consumer.subscribe(["message.sent"])
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline and not consumer.assignment():
            consumer.poll(0.1)
        assert consumer.assignment(), "Consumer must join before the send"
        sent = send(client, thread).json()["data"]
        assert Relay(store, ValidatingProducer(bootstrap, "messaging-service")).run_once() == 1
        deadline = time.monotonic() + 10
        received = None
        while time.monotonic() < deadline:
            message = consumer.poll(0.2)
            if message is None or message.error():
                continue
            envelope = json.loads(message.value())
            if envelope.get("payload", {}).get("message_id") == sent["message_id"]:
                received = validate_envelope(envelope, "message.sent")
                assert message.key().decode() == thread
                break
        assert received is not None, "Persisted message must reach Kafka"
        assert received["payload"]["receiver_id"] == "host-one"
        assert "message_text" not in received["payload"]
        assert store.messages.find_one({})["published"] is True
    finally:
        consumer.close()
