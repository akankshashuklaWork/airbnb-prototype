"""US-07 part 1 tests: POST /events/ingest (REQ-ANL-01/02, REQ-OBS-01).

A fake Kafka transport sits behind the real ValidatingProducer, so every published event passed the real contract.
No Docker needed. Run from the repo root:  .venv/bin/python -m pytest services/analytics-service/tests -q
"""
from __future__ import annotations

import json
import re
import time
from datetime import UTC, datetime

import jwt
import pytest

pytest.importorskip("fastapi")

from api_contract.conformance import load_endpoints  # noqa: E402
from app.config import Settings  # noqa: E402
from app.events.publisher import KafkaEventPublisher  # noqa: E402
from app.main import create_analytics_app  # noqa: E402
from event_contracts import sample_envelope  # noqa: E402
from fakes import MemoryStore  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from platform_kit.producer import ValidatingProducer  # noqa: E402

SETTINGS = Settings(jwt_secret="unit-test-secret-0123456789-abcdefghij")
VIEW = {"property_id": "property-0001", "host_id": "host-1", "city": "San Jose", "property_type": "LOFT", "source": "detail"}
STEP_FIELDS = {"trace_id", "event_type", "service", "timestamp", "latency_ms", "status", "error"}  # REQ-OBS-01


class FakeKafka:
    """Records what would have been sent. Proves the contract, not the broker."""

    def __init__(self):
        self.sent, self.fail = [], False

    def produce(self, topic, value, key, headers, on_delivery):
        if self.fail:
            raise RuntimeError("broker is down")
        self.sent.append((topic, json.loads(value), key.decode()))

    def poll(self, _t):
        return 0

    def flush(self, _t=None):
        return 0


def token(sub, role, secret=SETTINGS.jwt_secret, exp=None):
    return jwt.encode({"sub": sub, "role": role, "exp": exp or int(time.time()) + 600}, secret, algorithm="HS256")


def bearer(sub, role, **kw):
    return {"Authorization": f"Bearer {token(sub, role, **kw)}"}


def make_app(kafka, steps, store=None):
    publisher = KafkaEventPublisher(ValidatingProducer("unused", "analytics-service", producer=kafka))
    return create_analytics_app(publisher, SETTINGS, steps.append if store is None else None, store or MemoryStore())


@pytest.fixture
def kafka():
    return FakeKafka()


@pytest.fixture
def steps():
    return []


@pytest.fixture
def client(kafka, steps):
    return TestClient(make_app(kafka, steps), raise_server_exceptions=False)


def view(client, headers=None, **over):
    body = {"event_type": "property.viewed", "payload": VIEW, "session_id": "sess-1", **over}
    return client.post("/events/ingest", json=body, headers=headers or {})


def rejected(steps):
    return [s for s in steps if s["event_type"] == "envelope.rejected"]


# ------------------------------------------------------------------ client mode
def test_anonymous_view_is_published_with_a_built_envelope(client, kafka):
    r = view(client)
    assert r.status_code == 202
    assert r.json()["data"] == {"published": True, "topic": "property.viewed", "trace_id": r.json()["trace_id"]}
    [(topic, env, key)] = kafka.sent
    assert (topic, key, env["actor_id"]) == ("property.viewed", "property-0001", "guest-anonymous")
    assert env["trace_id"] == r.json()["trace_id"] == r.headers["X-Trace-Id"]  # one trace id from browser to broker
    assert re.fullmatch(r"view-sess-1-property-0001-\d{12}", env["idempotency_key"])
    assert "viewer_id" not in env["payload"]


def test_a_signed_in_viewer_is_taken_from_the_token_never_from_the_body(client, kafka):
    spoof = {**VIEW, "viewer_id": "guest-someone-else"}
    assert view(client, bearer("guest-me", "guest"), payload=spoof).status_code == 202
    env = kafka.sent[0][1]
    assert env["actor_id"] == "guest-me" and env["payload"]["viewer_id"] == "guest-me"
    view(client, payload=spoof)  # anonymous: a claimed identity is dropped
    assert "viewer_id" not in kafka.sent[1][1]["payload"]


def test_same_session_property_and_minute_give_the_same_idempotency_key(kafka, steps):
    pinned = datetime(2026, 11, 20, 9, 30, 15, tzinfo=UTC)
    app = make_app(kafka, steps)
    app.state.ingest.now = lambda: pinned
    c = TestClient(app)
    view(c), view(c), view(c, session_id="other")
    keys = [e["idempotency_key"] for _, e, _ in kafka.sent]
    assert keys[0] == keys[1] == "view-sess-1-property-0001-202611200930"  # the consumer dedupes on this
    assert keys[2] != keys[0]


@pytest.mark.parametrize(
    "payload",
    [
        {k: v for k, v in VIEW.items() if k != "city"}, {**VIEW, "source": "magic"}, {**VIEW, "extra": 1},
        {**VIEW, "property_id": 7}, {},
    ],
)
def test_a_bad_view_is_422_counted_and_never_published(client, kafka, steps, payload):
    r = view(client, payload=payload)
    error = r.json()["error"]
    assert r.status_code == 422 and error["code"] == "ENVELOPE_INVALID" and error["details"]["errors"]
    assert kafka.sent == [] and len(rejected(steps)) == 1


def test_clients_cannot_choose_another_event_type(client, kafka, steps):
    r = view(client, event_type="booking.approved")
    assert r.status_code == 422 and r.json()["error"]["details"]["code"] == "EVENT_TYPE_NOT_ALLOWED"
    assert kafka.sent == [] and len(rejected(steps)) == 1


@pytest.mark.parametrize(
    "body", [{}, {"event_type": "property.viewed"}, {"envelope": {}, "session_id": "s"}, {"unknown": 1}]
)
def test_the_request_must_pick_exactly_one_mode(client, kafka, body):
    assert client.post("/events/ingest", json=body).status_code == 422 and kafka.sent == []


# ------------------------------------------------------------------ envelope mode
def malformed():
    good = sample_envelope("property.viewed")
    without = lambda k: {a: b for a, b in good.items() if a != k}  # noqa: E731
    return [
        without("trace_id"), without("payload"), {**good, "extra_field": 1}, {**good, "timestamp": "yesterday"},
        {**good, "timestamp": "2026-11-20T10:00:00+05:30"}, {**good, "event_type": "property.exploded"},
        {**good, "event_type": "booking.approved"}, {**good, "payload": {"property_id": "p"}},
        {**good, "idempotency_key": "short"}, {**good, "actor_id": ""},
    ]


def test_ten_malformed_envelopes_give_ten_422s_nothing_published_and_ten_counted(client, kafka, steps):
    bodies = malformed()
    assert len(bodies) == 10
    results = [client.post("/events/ingest", json={"envelope": e}) for e in bodies]
    assert [r.status_code for r in results] == [422] * 10
    assert all(r.json()["error"]["code"] == "ENVELOPE_INVALID" for r in results)
    assert kafka.sent == [] and len(rejected(steps)) == 10  # rejected_envelopes += 10


def test_a_valid_view_envelope_is_published_as_given(client, kafka):
    env = sample_envelope("property.viewed")
    r = client.post("/events/ingest", json={"envelope": env})
    assert r.status_code == 202 and r.json()["data"]["trace_id"] == env["trace_id"]
    assert kafka.sent[0][1] == env


def test_a_valid_sensitive_envelope_needs_a_service_token(client, kafka, steps):
    env = sample_envelope("booking.approved")
    for headers in ({}, bearer("guest-1", "guest"), bearer("host-1", "host")):
        assert client.post("/events/ingest", json={"envelope": env}, headers=headers).status_code == 403
    assert kafka.sent == [] and [s["status"] for s in steps] == ["FORBIDDEN"] * 3
    ok = client.post("/events/ingest", json={"envelope": env}, headers=bearer("svc-booking", "service"))
    assert ok.status_code == 202 and kafka.sent[0][0] == "booking.approved"


# ------------------------------------------------------------------ tokens, broker, step log
def test_a_bad_token_is_401_but_no_token_is_fine(client, kafka):
    assert view(client, {"Authorization": "Bearer junk"}).status_code == 401
    assert view(client, bearer("guest-1", "guest", secret="x" * 40)).status_code == 401
    expired = view(client, bearer("guest-1", "guest", exp=int(time.time()) - 5))
    assert expired.status_code == 401 and expired.json()["error"]["code"] == "TOKEN_EXPIRED"
    assert view(client, {"Authorization": "Basic abc"}).status_code == 401 and kafka.sent == []
    assert view(client).status_code == 202


def test_a_broker_outage_is_503_so_the_client_knows_the_event_was_not_sent(client, kafka, steps):
    kafka.fail = True
    r = view(client)
    assert r.status_code == 503 and r.json()["error"]["code"] == "EVENT_BUS_UNAVAILABLE"
    assert steps[-1]["status"] == "FAILED" and steps[-1]["error"] == "EVENT_BUS_UNAVAILABLE"


def test_every_step_carries_the_seven_step_log_fields(client, steps):
    view(client)
    view(client, payload={})
    assert len(steps) == 2 and [s["status"] for s in steps] == ["PUBLISHED", "REJECTED"]
    for s in steps:
        assert STEP_FIELDS <= set(s) and s["service"] == "analytics-service" and isinstance(s["latency_ms"], float)
    assert steps[0]["error"] is None and steps[1]["error"]


def test_routes_are_a_subset_of_the_api_spec(client):
    paths = client.app.openapi()["paths"]
    actual = {(m.upper(), p) for p, methods in paths.items() for m in methods} - {("GET", "/health"), ("GET", "/ready")}
    assert ("POST", "/events/ingest") in actual and actual <= load_endpoints("analytics-service")
