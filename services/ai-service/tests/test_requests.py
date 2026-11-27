"""US-33 part 1 tests: POST /ai/requests and GET /ai/tasks/{id} (REQ-AI-01). Fakes for Kafka and Mongo.

Real Kafka and MongoDB: test_requests_real.py. From the repo root:  .venv/bin/python -m pytest services/ai-service/tests -q
"""
from __future__ import annotations

import time

import jwt
import pytest

pytest.importorskip("fastapi")

from api_contract.conformance import load_endpoints  # noqa: E402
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


def make(settings=SETTINGS):
    kafka, store, steps = FakeKafka(), MemoryTaskStore(), []
    publisher = KafkaEventPublisher(ValidatingProducer("unused", "ai-service", producer=kafka))
    app = create_ai_app(publisher, settings, store, steps.append)
    return TestClient(app, raise_server_exceptions=False), kafka, store, steps


def post(client, body=None, key="key-00000001", headers=None, **over):
    h = {"Idempotency-Key": key, **(headers if headers is not None else bearer())}
    return client.post("/ai/requests", json={"request_text": TEXT, **(body or {}), **over}, headers=h)


# ------------------------------------------------------------------ POST /ai/requests
def test_a_request_creates_a_waiting_task_and_publishes_one_event():
    client, kafka, store, _ = make()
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


def test_the_same_key_and_body_returns_the_same_task_and_publishes_once():
    client, kafka, store, steps = make()
    a, b = post(client), post(client)
    assert a.json()["data"] == b.json()["data"] and b.status_code == 202
    assert len(kafka.sent) == 1 and len(store.rows) == 1 and [s["status"] for s in steps] == ["PUBLISHED", "REPLAYED"]


def test_the_same_key_with_a_different_body_is_409():
    client, kafka, _, _ = make()
    post(client)
    r = post(client, request_text="A completely different request about Lisbon in spring")
    assert r.status_code == 409 and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED" and len(kafka.sent) == 1


def test_two_guests_may_use_the_same_key():
    client, kafka, store, _ = make()
    post(client, headers=bearer("guest-1")), post(client, headers=bearer("guest-2"))
    assert len(store.rows) == 2 and len(kafka.sent) == 2


def test_an_outage_is_503_and_a_retry_with_the_same_key_publishes_it_then():
    client, kafka, store, steps = make()
    kafka.fail = True
    r = post(client)
    assert r.status_code == 503 and r.json()["error"]["code"] == "EVENT_BUS_UNAVAILABLE"
    assert steps[-1]["status"] == "FAILED"
    [task] = store.rows.values()
    assert task["published"] is False and kafka.sent == []
    kafka.fail = False
    again = post(client)
    assert again.status_code == 202 and again.json()["data"]["task_id"] == task["task_id"]
    assert len(kafka.sent) == 1 and len(store.rows) == 1 and store.rows[task["task_id"]]["published"] is True


@pytest.mark.parametrize("over", [
    {"request_text": "too short"}, {"request_text": "x" * 1001}, {"request_text": "   " + "a" * 5 + "   "},
    {"max_results": 0}, {"max_results": 11}, {"unknown": 1}, {"disable_auditor": "maybe"},
])
def test_bad_bodies_are_422_and_nothing_is_stored_or_sent(over):
    client, kafka, store, _ = make()
    assert post(client, **over).status_code == 422 and kafka.sent == [] and store.rows == {}


@pytest.mark.parametrize("key", [None, "short", "has spaces in it!", "k" * 129])
def test_the_idempotency_key_is_required_and_checked(key):
    client, kafka, _, _ = make()
    headers = {**bearer()}
    extra = {"Idempotency-Key": key} if key else {}
    r = client.post("/ai/requests", json={"request_text": TEXT}, headers={**headers, **extra})
    assert r.status_code == 422 and kafka.sent == []


def test_fault_injection_is_refused_unless_the_server_enables_it():
    client, kafka, _, _ = make()
    assert post(client, inject_fault="delay:risk:30").status_code == 422 and kafka.sent == []
    on, kafka_on, _, _ = make(Settings(jwt_secret=SETTINGS.jwt_secret, fault_injection=True))
    r = post(on, inject_fault="delay:risk:30")
    assert r.status_code == 202 and kafka_on.sent[0][1]["payload"]["inject_fault"] == "delay:risk:30"


def test_only_a_signed_in_guest_may_ask():
    client, kafka, _, _ = make()
    assert post(client, headers={}).status_code == 401
    assert post(client, headers={"Authorization": "Bearer junk"}).status_code == 401
    assert post(client, headers=bearer(role="host")).status_code == 403
    assert post(client, headers=bearer(role="service")).status_code == 403
    assert post(client, headers=bearer(secret="a-different-secret-0123456789-abcdefgh")).status_code == 401
    assert kafka.sent == []


def test_a_database_outage_is_a_5xx_and_nothing_is_published():
    client, kafka, store, _ = make()
    store.down = True
    assert post(client).status_code >= 500 and kafka.sent == []


def test_every_step_carries_the_seven_step_log_fields():
    client, _, _, steps = make()
    post(client)
    assert {"trace_id", "event_type", "service", "timestamp", "latency_ms", "status", "error"} <= set(steps[0])
    assert steps[0]["service"] == "ai-service" and steps[0]["status"] == "PUBLISHED"


# ------------------------------------------------------------------ GET /ai/tasks/{id}
def test_the_owner_can_read_the_task_with_every_spec_field():
    client, _, _, _ = make()
    task_id = post(client).json()["data"]["task_id"]
    r = client.get(f"/ai/tasks/{task_id}", headers=bearer())
    d = r.json()["data"]
    assert r.status_code == 200 and d["state"] == "WAITING" and d["task_id"] == task_id
    assert set(d["agents"]) == {"parser", "matcher", "risk", "value", "auditor", "chair"}
    assert {a["status"] for a in d["agents"].values()} == {"WAITING"}
    counts = (d["round"], d["challenges_count"], d["votes_count"], d["missing_agents"], d["result_available"])
    assert counts == (0, 0, 0, [], False)
    assert d["requirements"] is None and d["plan"] is None and d["state_history"][0]["state"] == "WAITING"
    assert d["warnings"] == []


def test_another_guest_gets_403_and_an_unknown_task_gets_404():
    client, _, _, _ = make()
    task_id = post(client).json()["data"]["task_id"]
    other = client.get(f"/ai/tasks/{task_id}", headers=bearer("guest-2"))
    assert other.status_code == 403 and other.json()["error"]["code"] == "NOT_OWNER"
    missing = client.get("/ai/tasks/task-nope", headers=bearer())
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "TASK_NOT_FOUND"
    assert client.get(f"/ai/tasks/{task_id}").status_code == 401
    assert client.get(f"/ai/tasks/{task_id}", headers=bearer(role="host")).status_code == 403


def test_routes_are_a_subset_of_the_api_spec():
    client, _, _, _ = make()
    paths = client.app.openapi()["paths"]
    actual = {(m.upper(), p) for p, methods in paths.items() for m in methods} - {("GET", "/health"), ("GET", "/ready")}
    assert {("POST", "/ai/requests"), ("GET", "/ai/tasks/{task_id}")} <= actual <= load_endpoints("ai-service")
