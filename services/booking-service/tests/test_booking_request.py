"""US-19 part 1 contract tests: POST /bookings/request (no Kafka or database needed; both are replaced by fakes).

Run from the repo root:  .venv/bin/python -m pytest services/booking-service/tests -q
"""
from __future__ import annotations

import time
import uuid
from datetime import date, timedelta

import jwt
import pytest
from api_contract.conformance import compare_routes, load_endpoints
from app.config import Settings
from app.main import create_booking_app
from app.repository.base import RepositoryUnavailable
from app.repository.memory import InMemoryIdempotencyRepository
from event_contracts import validate_envelope
from fastapi.testclient import TestClient
from platform_kit import PublishError

SETTINGS = Settings(jwt_secret="unit-test-secret-0123456789-abcdefghij")
GUEST = "guest-11111111-1111-4111-8111-111111111111"
OTHER_GUEST = "guest-22222222-2222-4222-8222-222222222222"
URL = "/bookings/request"


class FakePublisher:
    def __init__(self) -> None:
        self.sent: list[tuple[str, dict, str | None]] = []
        self.down = False
        self.log: list[str] = []

    def publish(self, topic, envelope, *, key=None, flush=False):
        if self.down:
            raise PublishError("broker unreachable")
        assert flush, "the API must wait for the broker before answering 202"
        self.sent.append((topic, envelope, key))
        self.log.append("publish")


class OrderedRepo(InMemoryIdempotencyRepository):
    def __init__(self, log: list[str]) -> None:
        super().__init__()
        self._log = log

    def save(self, *args, **kwargs):
        self._log.append("save")
        return super().save(*args, **kwargs)


def token(sub: str = GUEST, role: str = "guest") -> dict[str, str]:
    now = int(time.time())
    return {"Authorization": "Bearer " + jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600},
                                                    SETTINGS.jwt_secret, algorithm="HS256")}


def body(**over):
    start = date.today() + timedelta(days=30)
    base = {"property_id": "property-abc123", "check_in": start.isoformat(),
            "check_out": (start + timedelta(days=3)).isoformat(), "guest_count": 2}
    return {**base, **over}


def new_key() -> str:
    return f"it-{uuid.uuid4()}"


@pytest.fixture
def pub():
    return FakePublisher()


@pytest.fixture
def repo(pub):
    return OrderedRepo(pub.log)


@pytest.fixture
def client(repo, pub):
    return TestClient(create_booking_app(repo, pub, SETTINGS), raise_server_exceptions=False)


def post(client, payload=None, key=None, headers=None):
    h = {**(headers or token())}
    if key is not False:
        h["Idempotency-Key"] = key or new_key()
    return client.post(URL, json=payload if payload is not None else body(), headers=h)


# ------------------------------------------------------------------------------------------------ the happy path
def test_valid_request_is_accepted_and_publishes_one_valid_event(client, pub):
    key = new_key()
    r = post(client, key=key)
    assert r.status_code == 202
    data = r.json()["data"]
    assert data["status"] == "PROCESSING" and data["idempotency_key"] == key
    assert data["reservation_id"].startswith("reservation-")

    assert len(pub.sent) == 1
    topic, env, msg_key = pub.sent[0]
    assert topic == "booking.requested" and msg_key == "property-abc123"  # Kafka key = property_id (serialises per property)
    validate_envelope(env, "booking.requested")  # the real contract, not a copy of it
    assert env["actor_id"] == GUEST and env["payload"]["guest_id"] == GUEST
    assert env["payload"]["reservation_id"] == data["reservation_id"]
    assert env["idempotency_key"] == f"booking-request-{key}"
    assert env["trace_id"] == r.json()["trace_id"] == r.headers["X-Trace-Id"]


def test_optional_fields_are_carried_and_null_ones_are_left_out(client, pub):
    post(client, body(guest_message="Late arrival", ai_task_id="task-123"))
    post(client, body())
    assert pub.sent[0][1]["payload"]["guest_message"] == "Late arrival"
    assert pub.sent[0][1]["payload"]["ai_task_id"] == "task-123"
    assert "guest_message" not in pub.sent[1][1]["payload"]


# ------------------------------------------------------------------------------------------------ idempotency
def test_same_key_same_request_replays_the_answer_without_a_second_event(client, pub):
    key = new_key()
    first, second = post(client, key=key), post(client, key=key)
    assert first.status_code == second.status_code == 202
    assert first.json()["data"] == second.json()["data"]
    assert len(pub.sent) == 1


def test_accepted_request_replays_after_check_in_date_passes(client, pub, monkeypatch):
    key = new_key()
    check_in = date.today()
    payload = body(check_in=check_in.isoformat(), check_out=(check_in + timedelta(days=3)).isoformat())
    accepted = post(client, payload, key=key)
    assert accepted.status_code == 202

    class Tomorrow(date):
        @classmethod
        def today(cls):
            return check_in + timedelta(days=1)

    monkeypatch.setattr("app.models.booking.date", Tomorrow)
    monkeypatch.setattr("app.domain.bookings.date", Tomorrow, raising=False)
    replay = post(client, payload, key=key)
    assert replay.status_code == 202
    assert replay.json()["data"] == accepted.json()["data"]
    assert len(pub.sent) == 1
    assert post(client, payload).status_code == 422  # a fresh booking with past dates is still invalid
    assert post(client, {**payload, "guest_count": 3}, key=key).status_code == 409
    assert len(pub.sent) == 1


def test_same_key_different_request_is_a_409(client, pub):
    key = new_key()
    post(client, key=key)
    r = post(client, body(guest_count=3), key=key)
    assert r.status_code == 409 and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert len(pub.sent) == 1


def test_reservation_id_is_reproducible_from_guest_and_key():
    key = new_key()
    ids = []
    for _ in range(2):  # two separate app instances, as after a restart
        p = FakePublisher()
        c = TestClient(create_booking_app(OrderedRepo(p.log), p, SETTINGS))
        ids.append(post(c, key=key).json()["data"]["reservation_id"])
    assert ids[0] == ids[1]


def test_two_guests_with_the_same_key_get_different_reservations(client):
    key = new_key()
    a = post(client, key=key, headers=token(GUEST)).json()["data"]["reservation_id"]
    b = post(client, key=key, headers=token(OTHER_GUEST)).json()["data"]["reservation_id"]
    assert a != b


@pytest.mark.parametrize("key", [False, "short", "has spaces in it!", "x" * 101])
def test_missing_or_malformed_idempotency_key_is_422(client, pub, key):
    r = post(client, key=key)
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert pub.sent == []


# ------------------------------------------------------------------------------------------------ who may call it
def test_no_token_is_401(client, pub):
    r = client.post(URL, json=body(), headers={"Idempotency-Key": new_key()})
    assert r.status_code == 401 and pub.sent == []


@pytest.mark.parametrize("role", ["host", "service"])
def test_only_guests_can_request(client, pub, role):
    r = post(client, headers=token("host-33333333-3333-4333-8333-333333333333", role))
    assert r.status_code == 403 and pub.sent == []


# ------------------------------------------------------------------------------------------------ validation
@pytest.mark.parametrize("over", [
    {"check_in": (date.today() - timedelta(days=1)).isoformat(), "check_out": date.today().isoformat()},
    {"check_out": (date.today() + timedelta(days=30)).isoformat()},  # same day as check_in
    {"check_out": (date.today() + timedelta(days=61)).isoformat()},  # 31 nights
    {"guest_count": 0}, {"guest_count": 17}, {"property_id": "x"}, {"guest_message": "x" * 1001},
    {"surprise": "field"},  # unknown fields are rejected (REQ-SEC-03)
])
def test_invalid_requests_are_422_and_publish_nothing(client, pub, over):
    r = post(client, body(**over))
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert pub.sent == []


# ------------------------------------------------------------------------------------------------ failures
def test_broker_down_is_503_and_a_retry_with_the_same_key_then_works(client, pub):
    key = new_key()
    pub.down = True
    r = post(client, key=key)
    assert r.status_code == 503 and r.json()["error"]["code"] == "EVENT_BUS_UNAVAILABLE"
    pub.down = False
    retry = post(client, key=key)  # nothing was saved, so this is a fresh request, not a replay of a lie
    assert retry.status_code == 202 and len(pub.sent) == 1


def test_event_is_published_before_the_idempotency_row_is_saved(client, pub):
    post(client)
    assert pub.log == ["publish", "save"]


def test_database_down_is_503(pub):
    class DownRepo(InMemoryIdempotencyRepository):
        def get(self, *a):
            raise RepositoryUnavailable("mysql gone")

    c = TestClient(create_booking_app(DownRepo(), pub, SETTINGS), raise_server_exceptions=False)
    r = post(c)
    assert r.status_code == 503 and r.json()["error"]["code"] == "DATABASE_UNAVAILABLE" and pub.sent == []


# ------------------------------------------------------------------------------------------------ conformance
def test_the_route_is_in_the_api_spec_and_nothing_extra_is_exposed(client):
    missing, extra = compare_routes(client.app, load_endpoints("booking-service"))
    assert extra == []  # no endpoint outside docs/api-specification.md
    assert ("POST", "/bookings/request") not in missing  # found through include_router (fixed in PR 6)
