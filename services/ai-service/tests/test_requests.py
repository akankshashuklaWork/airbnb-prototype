"""US-33 part 1 tests: POST /ai/requests (REQ-AI-01). Fakes for Kafka and Mongo, no Docker needed."""
from __future__ import annotations

import time

import jwt
import pytest

pytest.importorskip("fastapi")

from app.config import Settings  # noqa: E402
from app.events.publisher import KafkaEventPublisher  # noqa: E402
from app.main import create_ai_app  # noqa: E402
from fakes import FakeKafka, MemoryTaskStore  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from platform_kit.producer import ValidatingProducer  # noqa: E402

SETTINGS = Settings(jwt_secret="unit-test-secret-0123456789-abcdefghij")
TEXT = "Two nights in San Jose for two, under $250, parking and a kitchen, rating 4.5+"


def bearer(sub="guest-1", role="guest", secret=SETTINGS.jwt_secret):
    token = jwt.encode({"sub": sub, "role": role, "exp": int(time.time()) + 600}, secret, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def make():
    kafka, store, steps = FakeKafka(), MemoryTaskStore(), []
    publisher = KafkaEventPublisher(ValidatingProducer("unused", "ai-service", producer=kafka))
    app = create_ai_app(publisher, SETTINGS, store, steps.append)
    return TestClient(app, raise_server_exceptions=False), kafka, store, steps


def post(client, body=None, key="key-00000001", headers=None, **over):
    h = {"Idempotency-Key": key, **(headers if headers is not None else bearer())}
    return client.post("/ai/requests", json={"request_text": TEXT, **(body or {}), **over}, headers=h)


def test_a_request_creates_a_waiting_task_and_publishes_one_event():
    client, kafka, store, steps = make()
    r = post(client, max_results=5)
    data = r.json()["data"]
    assert r.status_code == 202 and data["state"] == "WAITING"
    assert data["stream_url"] == f"/ai/tasks/{data['task_id']}/stream"
    [(topic, env, key)] = kafka.sent
    assert (topic, env["event_type"], key) == ("ai.requests", "ai.requests.created", data["trace_id"])
    assert env["trace_id"] == data["trace_id"] and env["actor_id"] == "guest-1"
    assert env["payload"] == {"task_id": data["task_id"], "guest_id": "guest-1", "request_text": TEXT, "max_results": 5}
    task = store.rows[data["task_id"]]
    assert task["state"] == "WAITING" and task["published"] is True and task["state_history"][0]["state"] == "WAITING"
    assert {"trace_id", "event_type", "service", "timestamp", "latency_ms", "status", "error"} <= set(steps[0])


def test_a_bus_outage_is_503_and_the_event_is_not_sent():
    client, kafka, _, steps = make()
    kafka.fail = True
    r = post(client)
    assert r.status_code == 503 and r.json()["error"]["code"] == "EVENT_BUS_UNAVAILABLE"
    assert steps[-1]["status"] == "FAILED" and kafka.sent == []


@pytest.mark.parametrize("over", [
    {"request_text": "too short"}, {"request_text": "x" * 1001}, {"request_text": "   a   "}, {"max_results": 0},
    {"unknown": 1}, {"disable_auditor": "maybe"},
])
def test_bad_bodies_are_422_and_nothing_is_stored_or_sent(over):
    client, kafka, store, _ = make()
    assert post(client, **over).status_code == 422 and kafka.sent == [] and store.rows == {}


@pytest.mark.parametrize("key", [None, "short", "has spaces in it!"])
def test_the_idempotency_key_is_required_and_checked(key):
    client, kafka, _, _ = make()
    headers = {**bearer(), **({"Idempotency-Key": key} if key else {})}
    r = client.post("/ai/requests", json={"request_text": TEXT}, headers=headers)
    assert r.status_code == 422 and kafka.sent == []


def test_only_a_signed_in_guest_may_ask():
    client, kafka, _, _ = make()
    assert post(client, headers={}).status_code == 401
    assert post(client, headers=bearer(role="host")).status_code == 403
    assert kafka.sent == []
