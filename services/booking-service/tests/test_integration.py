"""US-19 part 1 integration tests against a REAL MySQL (port 3307) and a REAL Kafka (port 9092).

Skipped automatically when either is not reachable. Run from the repo root with the stack up (`make up && make topics`):
    .venv/bin/python -m pytest services/booking-service/tests/test_integration.py -v -s
-s prints the raw Kafka record that was consumed (partition, offset, key, envelope): that is the evidence.
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

import jwt
import pymysql
import pytest
from app.config import BOOKING_DB_NAME, Settings, load_settings
from app.main import create_booking_app
from app.repository.base import IdempotencyRecord, RepositoryUnavailable
from app.repository.mysql import MySQLIdempotencyRepository
from event_contracts import validate_envelope
from fastapi.testclient import TestClient
from platform_kit import ValidatingProducer

SETTINGS = Settings(**{**load_settings().__dict__, "jwt_secret": "integration-secret-0123456789-abcdefgh"})
GUEST = f"guest-it-{uuid.uuid4()}"
TOPIC = "booking.requested"


@pytest.fixture(scope="module")
def repo():
    r = MySQLIdempotencyRepository(SETTINGS)
    try:
        r.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable on {SETTINGS.mysql_host}:{SETTINGS.mysql_port}: {exc}")
    yield r
    conn = pymysql.connect(
        host=SETTINGS.mysql_host,
        port=SETTINGS.mysql_port,
        user=SETTINGS.mysql_user,
        password=SETTINGS.mysql_password,
        database=BOOKING_DB_NAME,
        autocommit=True,
    )
    with conn.cursor() as cur:  # tidy up: this run's rows only
        cur.execute("DELETE FROM api_idempotency WHERE actor_id LIKE %s", ("guest-it-%",))
    conn.close()


@pytest.fixture(scope="module")
def kafka():
    from confluent_kafka.admin import AdminClient

    try:
        meta = AdminClient({"bootstrap.servers": SETTINGS.kafka_bootstrap}).list_topics(TOPIC, timeout=4)
        if TOPIC not in meta.topics or meta.topics[TOPIC].error is not None:
            pytest.skip(f"topic {TOPIC} missing: run `make topics`")
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Kafka not reachable on {SETTINGS.kafka_bootstrap}: {exc}")
    return SETTINGS.kafka_bootstrap


def auth(sub: str = GUEST, role: str = "guest") -> dict[str, str]:
    now = int(time.time())
    token = jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600}, SETTINGS.jwt_secret, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


def body() -> dict:
    start = date.today() + timedelta(days=40)
    return {
        "property_id": "property-it-0001",
        "check_in": start.isoformat(),
        "check_out": (start + timedelta(days=2)).isoformat(),
        "guest_count": 2,
    }


def read_topic(bootstrap: str, timeout: float = 40.0) -> list[tuple[dict, str, int, int]]:
    """Read the whole topic from the start with a throwaway consumer group: (envelope, key, partition, offset)."""
    from confluent_kafka import Consumer, KafkaError

    consumer = Consumer(
        {
            "bootstrap.servers": bootstrap,
            "group.id": f"it-{uuid.uuid4()}",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
            "enable.partition.eof": True,
        }
    )
    partitions = len(consumer.list_topics(TOPIC, timeout=10).topics[TOPIC].partitions)
    consumer.subscribe([TOPIC])
    seen_eof: set[int] = set()
    records: list[tuple[dict, str, int, int]] = []
    deadline = time.time() + timeout
    try:
        while time.time() < deadline and len(seen_eof) < partitions:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    seen_eof.add(msg.partition())
                    continue
                raise RuntimeError(msg.error())
            try:
                envelope = json.loads(msg.value())
            except (ValueError, TypeError):
                continue  # other tests put deliberately malformed (poison) messages on this topic: not ours, skip them
            if isinstance(envelope, dict):
                records.append((envelope, (msg.key() or b"").decode(), msg.partition(), msg.offset()))  # a key may be absent
    finally:
        consumer.close()
    return records


# ----------------------------------------------------------------------------------------------------- MySQL
def test_mysql_round_trip_returns_exactly_what_was_saved(repo):
    key = f"it-{uuid.uuid4()}"
    data = {"reservation_id": "reservation-x", "status": "PROCESSING", "idempotency_key": key}
    rec = IdempotencyRecord("a" * 64, 202, data)
    assert repo.save(key, "POST /bookings/request", GUEST, rec) is True
    assert repo.get(key, "POST /bookings/request", GUEST) == rec
    assert repo.get(key, "POST /bookings/request", "guest-it-someone-else") is None  # the key is per guest


def test_mysql_ten_parallel_saves_of_one_key_exactly_one_wins(repo):
    key = f"it-{uuid.uuid4()}"
    data = {"reservation_id": "reservation-y", "status": "PROCESSING", "idempotency_key": key}
    rec = IdempotencyRecord("b" * 64, 202, data)
    barrier = threading.Barrier(10)

    def attempt(_):
        barrier.wait()
        return repo.save(key, "POST /bookings/request", GUEST, rec)

    with ThreadPoolExecutor(10) as pool:
        results = list(pool.map(attempt, range(10)))
    assert results.count(True) == 1 and results.count(False) == 9  # the PRIMARY KEY is the guard


# ----------------------------------------------------------------------------------------------------- Kafka
def test_request_is_published_to_real_kafka_once_even_when_replayed(repo, kafka):
    client = TestClient(create_booking_app(repo, None, SETTINGS), raise_server_exceptions=False)  # real producer, real MySQL
    key = f"it-{uuid.uuid4()}"
    first = client.post("/bookings/request", json=body(), headers={**auth(), "Idempotency-Key": key})
    replay = client.post("/bookings/request", json=body(), headers={**auth(), "Idempotency-Key": key})
    assert first.status_code == replay.status_code == 202
    assert first.json()["data"] == replay.json()["data"]

    ours = [r for r in read_topic(kafka) if r[0].get("idempotency_key") == f"booking-request-{key}"]
    assert len(ours) == 1, f"expected exactly one event for the key, found {len(ours)}"  # the replay published nothing
    env, msg_key, partition, offset = ours[0]
    validate_envelope(env, TOPIC)
    assert msg_key == "property-it-0001" and env["actor_id"] == GUEST
    assert env["trace_id"] == first.json()["trace_id"]
    print(f"\nRAW KAFKA RECORD topic={TOPIC} partition={partition} offset={offset} key={msg_key}")
    print(json.dumps(env, indent=2))


def test_unreachable_broker_gives_503_and_saves_nothing(repo):
    fast_fail = {"message.timeout.ms": 2000, "socket.timeout.ms": 1000}  # fail in seconds, not the 5-minute default
    dead = ValidatingProducer("127.0.0.1:1", "booking-service", extra_config=fast_fail)
    client = TestClient(create_booking_app(repo, dead, SETTINGS), raise_server_exceptions=False)
    key = f"it-{uuid.uuid4()}"
    started = time.time()
    r = client.post("/bookings/request", json=body(), headers={**auth(), "Idempotency-Key": key})
    assert r.status_code == 503 and r.json()["error"]["code"] == "EVENT_BUS_UNAVAILABLE"
    assert time.time() - started < 20
    assert repo.get(key, "POST /bookings/request", GUEST) is None  # nothing saved, so the same key can be retried
