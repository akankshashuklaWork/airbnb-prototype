"""US-19 part 2b end-to-end tests on REAL services: property-service (a real process), MySQL and Kafka.

    guest -> POST /bookings/request -> Kafka booking.requested -> booking-worker -> property-service (HTTP) -> booking_db
          -> outbox relay -> Kafka booking.pending / booking.rejected

Skipped automatically when MySQL or Kafka is not reachable. Needs `make up && make topics`. Run from the repo root:
    .venv/bin/python -m pytest services/booking-service/tests/test_e2e.py -v -s
-s prints the raw Kafka records (partition, offset, envelope): that is the evidence.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import jwt
import pymysql
import pytest
from app.clients.property_client import HttpPropertyDirectory
from app.config import BOOKING_DB_NAME, Settings, load_settings
from app.main import create_booking_app
from app.repository.base import RepositoryUnavailable
from app.repository.mysql import MySQLIdempotencyRepository
from app.repository.reservations_mysql import MySQLReservationRepository
from app.worker.factory import build_processor
from event_contracts import make_envelope, validate_envelope
from fastapi.testclient import TestClient
from platform_kit import ConsumerRunner, OutboxRelay, ValidatingProducer

SETTINGS = Settings(**{**load_settings().__dict__, "jwt_secret": "e2e-secret-0123456789-abcdefghijklmnop"})
GROUP = f"it-e2e-booking-worker-{uuid.uuid4().hex[:8]}"
ROOT = Path(__file__).resolve().parents[3]
HOST = f"host-e2e-{uuid.uuid4().hex[:8]}"
GUEST = f"guest-e2e-{uuid.uuid4().hex[:8]}"
CREATED_PROPERTIES: list[str] = []


def token(sub: str, role: str) -> dict[str, str]:
    now = int(time.time())
    return {
        "Authorization": "Bearer "
        + jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 900}, SETTINGS.jwt_secret, algorithm="HS256")
    }


def wait_for(check, what: str, timeout: float = 40.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        found = check()
        if found:
            return found
        time.sleep(0.2)
    pytest.fail(f"timed out waiting for {what}")


def db(sql: str, args=()):
    conn = pymysql.connect(
        host=SETTINGS.mysql_host,
        port=SETTINGS.mysql_port,
        user=SETTINGS.mysql_user,
        password=SETTINGS.mysql_password,
        database=BOOKING_DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )
    with conn.cursor() as cur:
        cur.execute(sql, args)
        rows = cur.fetchall()
    conn.close()
    return rows


def read_topic(topic: str, timeout: float = 40.0) -> list[tuple[dict, str, int, int]]:
    """The whole topic from the start, through a throwaway group: (envelope, key, partition, offset)."""
    from confluent_kafka import Consumer, KafkaError

    consumer = Consumer(
        {
            "bootstrap.servers": SETTINGS.kafka_bootstrap,
            "group.id": f"it-{uuid.uuid4()}",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
            "enable.partition.eof": True,
        }
    )
    parts = len(consumer.list_topics(topic, timeout=10).topics[topic].partitions)
    consumer.subscribe([topic])
    eof: set[int] = set()
    out: list[tuple[dict, str, int, int]] = []
    deadline = time.time() + timeout
    try:
        while time.time() < deadline and len(eof) < parts:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    eof.add(msg.partition())
                    continue
                raise RuntimeError(msg.error())
            try:
                envelope = json.loads(msg.value())
            except (ValueError, TypeError):
                continue  # other tests put deliberately malformed (poison) messages on these topics: not ours, skip them
            if isinstance(envelope, dict):
                out.append((envelope, (msg.key() or b"").decode(), msg.partition(), msg.offset()))
    finally:
        consumer.close()
    return out


class PropertyService:
    """The real property-service as a child process, so it can be stopped and started again (the outage test)."""

    def __init__(self) -> None:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}"
        self.proc: subprocess.Popen | None = None

    def start(self) -> None:
        env = {
            **os.environ,
            "JWT_SECRET": SETTINGS.jwt_secret,
            "MYSQL_HOST": SETTINGS.mysql_host,
            "MYSQL_PORT": str(SETTINGS.mysql_port),
            "PYTHONPATH": ":".join(
                str(ROOT / p) for p in ("shared/event-contracts/src", "shared/platform/src", "shared/api-contract/src")
            ),
        }
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(self.port), "--log-level", "warning"],
            cwd=ROOT / "services/property-service",
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        def healthy() -> bool:
            try:
                return httpx.get(f"{self.url}/health", timeout=1).status_code == 200
            except httpx.HTTPError:
                return False

        wait_for(healthy, "property-service to start", 30)

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=10)


@pytest.fixture(scope="module")
def stack():
    repo = MySQLReservationRepository(SETTINGS)
    try:
        repo.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable: {exc}")
    from confluent_kafka.admin import AdminClient

    try:
        topics = AdminClient({"bootstrap.servers": SETTINGS.kafka_bootstrap}).list_topics(timeout=4).topics
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Kafka not reachable: {exc}")
    for needed in ("booking.requested", "booking.pending", "booking.rejected", "booking.requested.dlq"):
        if needed not in topics:
            pytest.skip(f"topic {needed} missing: run `make topics`")
    return repo


@pytest.fixture(scope="module")
def property_service(stack):
    service = PropertyService()
    try:
        service.start()
    except BaseException:
        service.stop()
        raise
    yield service
    service.stop()


@pytest.fixture(scope="module")
def worker(stack, property_service):
    processor = build_processor(
        SETTINGS, group=GROUP, repo=stack, directory=HttpPropertyDirectory(property_service.url, timeout=2.0)
    )
    runner = ConsumerRunner(SETTINGS.kafka_bootstrap, GROUP, ["booking.requested"], processor, auto_offset_reset="latest")
    runner.wait_for_assignment()  # join first, so nothing sent below is missed
    stop = threading.Event()
    thread = threading.Thread(target=runner.run, args=(stop.is_set,), daemon=True)
    thread.start()
    yield processor
    stop.set()
    thread.join(timeout=15)
    runner.close()
    db("DELETE FROM reservations WHERE guest_id = %s", (GUEST,))
    db("DELETE FROM processed_events WHERE consumer_group = %s", (GROUP,))
    for pid in CREATED_PROPERTIES:
        db("DELETE FROM outbox_events WHERE msg_key = %s", (pid,))
    db("DELETE FROM api_idempotency WHERE actor_id = %s", (GUEST,))


@pytest.fixture(scope="module")
def api(stack):
    return TestClient(
        create_booking_app(MySQLIdempotencyRepository(SETTINGS), None, SETTINGS), raise_server_exceptions=False
    )


@pytest.fixture(scope="module")
def relay(stack):
    def run_until_empty() -> int:
        published = 0
        relay_ = OutboxRelay(
            stack.connect, ValidatingProducer(SETTINGS.kafka_bootstrap, "booking-worker"), service="booking-worker"
        )
        for _ in range(5):
            n = relay_.run_once()
            published += n
            if n == 0:
                break
        return published

    return run_until_empty


def make_property(property_service: PropertyService, **over) -> str:
    body = {
        "title": "E2E loft",
        "description": "Created by the end-to-end test.",
        "property_type": "LOFT",
        "address_line": "1 Main St",
        "city": "San Jose",
        "state": "CA",
        "capacity": 4,
        "bedrooms": 1,
        "bathrooms": 1.5,
        "nightly_price": 120,
        "cleaning_fee": 25,
        **over,
    }
    r = httpx.post(f"{property_service.url}/properties/create", json=body, headers=token(HOST, "host"), timeout=5)
    assert r.status_code == 201, r.text
    pid = r.json()["data"]["property_id"]
    CREATED_PROPERTIES.append(pid)
    return pid


def request_booking(api, property_id: str, nights: int = 2, offset_days: int = 60) -> tuple[str, date, date]:
    start = date.today() + timedelta(days=offset_days)
    end = start + timedelta(days=nights)
    r = api.post(
        "/bookings/request",
        headers={**token(GUEST, "guest"), "Idempotency-Key": f"e2e-{uuid.uuid4()}"},
        json={"property_id": property_id, "check_in": start.isoformat(), "check_out": end.isoformat(), "guest_count": 2},
    )
    assert r.status_code == 202, r.text
    return r.json()["data"]["reservation_id"], start, end


def reservation(rid: str, status: str | None = None):
    rows = db("SELECT * FROM reservations WHERE reservation_id = %s", (rid,))
    return rows[0] if rows and (status is None or rows[0]["status"] == status) else None


def event_for(topic: str, rid: str):
    """The record about this reservation: its own id, or (in a dead-letter record) inside the original message."""

    def about(payload: dict) -> bool:
        return payload.get("reservation_id") == rid or rid in str(payload.get("original_message", ""))

    found = read_topic(topic)
    return next(((env, key, part, off) for env, key, part, off in found if about(env.get("payload") or {})), None)


# ---------------------------------------------------------------------------------------------------- the demo path
def test_a_request_becomes_pending_and_booking_pending_reaches_kafka(api, worker, property_service, relay):
    pid = make_property(property_service)
    rid, start, end = request_booking(api, pid, nights=2)

    row = wait_for(lambda: reservation(rid, "PENDING"), "the worker to create the reservation")
    assert row["host_id"] == HOST and row["guest_id"] == GUEST and row["property_id"] == pid
    price = json.loads(row["price_breakdown"]) if isinstance(row["price_breakdown"], str) else row["price_breakdown"]
    assert Decimal(str(price["total"])) == Decimal("2") * Decimal("120") + Decimal("25") + Decimal(
        "24"
    )  # 240 + 25 + 10% fee
    assert [
        h["to_status"] for h in db("SELECT to_status FROM reservation_status_history WHERE reservation_id=%s", (rid,))
    ] == ["PENDING"]

    assert relay() >= 1  # the outbox relay publishes what the worker saved
    env, key, partition, offset = wait_for(lambda: event_for("booking.pending", rid), "booking.pending on Kafka")
    validate_envelope(env, "booking.pending")
    assert key == pid and env["payload"]["host_id"] == HOST
    print(f"\nRAW KAFKA RECORD topic=booking.pending partition={partition} offset={offset} key={key}")
    print(json.dumps(env, indent=2))


def test_blocked_dates_are_rejected_and_booking_rejected_reaches_kafka(api, worker, property_service, relay):
    pid = make_property(property_service)
    start = date.today() + timedelta(days=80)
    end = start + timedelta(days=3)
    blocked = httpx.post(
        f"{property_service.url}/properties/availability",
        headers=token(HOST, "host"),
        timeout=5,
        json={"action": "BLOCK", "property_id": pid, "start_date": start.isoformat(), "end_date": end.isoformat()},
    )
    assert blocked.status_code == 201, blocked.text

    rid, _, _ = request_booking(api, pid, nights=2, offset_days=81)  # overlaps the blocked nights
    row = wait_for(lambda: reservation(rid, "REJECTED"), "the worker to reject the request")
    assert db("SELECT reason FROM reservation_status_history WHERE reservation_id=%s", (rid,)) == [
        {"reason": "DATES_UNAVAILABLE"}
    ]
    assert row["host_id"] == HOST  # a rejected request still knows whose listing it was

    relay()
    env, key, partition, offset = wait_for(lambda: event_for("booking.rejected", rid), "booking.rejected on Kafka")
    validate_envelope(env, "booking.rejected")
    assert env["payload"]["reason_code"] == "DATES_UNAVAILABLE"
    print(f"\nRAW KAFKA RECORD topic=booking.rejected partition={partition} offset={offset} key={key}")
    print(json.dumps(env, indent=2))


def test_the_same_kafka_message_delivered_twice_makes_one_reservation(api, worker, property_service):
    pid = make_property(property_service)
    rid = f"reservation-{uuid.uuid4()}"
    start = date.today() + timedelta(days=100)
    env = make_envelope(
        "booking.requested",
        "reservation",
        rid,
        {
            "reservation_id": rid,
            "property_id": pid,
            "guest_id": GUEST,
            "check_in": start.isoformat(),
            "check_out": (start + timedelta(days=2)).isoformat(),
            "guest_count": 2,
        },
        actor_id=GUEST,
        idempotency_key=f"booking-request-e2e-{uuid.uuid4()}",
    )
    producer = ValidatingProducer(SETTINGS.kafka_bootstrap, "booking-service")
    producer.publish("booking.requested", env, key=pid, flush=True)
    wait_for(lambda: reservation(rid, "PENDING"), "the first delivery")
    skipped = worker.stats["DUPLICATE_SKIPPED"]
    producer.publish("booking.requested", env, key=pid, flush=True)  # Kafka delivers at least once: simulate the repeat
    wait_for(lambda: worker.stats["DUPLICATE_SKIPPED"] > skipped, "the worker to skip the repeat")
    assert len(db("SELECT 1 FROM reservations WHERE reservation_id=%s", (rid,))) == 1
    assert len(db("SELECT 1 FROM reservation_status_history WHERE reservation_id=%s", (rid,))) == 1


# ---------------------------------------------------------------------------------------------------- REQ-BOOK-10
def test_property_service_outage_retries_then_dead_letters_and_a_replay_succeeds(api, worker, property_service):
    pid = make_property(property_service)
    property_service.stop()  # the dependency goes down
    retries_before, dlq_before = worker.stats["RETRY"], worker.stats["DLQ"]
    try:
        rid, _, _ = request_booking(api, pid, nights=2, offset_days=120)
        wait_for(lambda: worker.stats["DLQ"] > dlq_before, "the worker to give up and dead-letter the message", 60)
        assert worker.stats["RETRY"] - retries_before == 2  # 3 attempts in all: tried, retried twice, then dead-lettered
        assert reservation(rid) is None  # nothing half-saved
        dead = wait_for(lambda: event_for("booking.requested.dlq", rid), "the record in booking.requested.dlq")
    finally:
        property_service.start()  # the dependency comes back
    dlq_env, _, partition, offset = dead
    assert dlq_env["payload"]["failure_class"] == "TRANSIENT_EXHAUSTED" and dlq_env["payload"]["attempts"] == 3
    print(f"\nRAW DLQ RECORD topic=booking.requested.dlq partition={partition} offset={offset}")
    print(
        json.dumps(
            {k: dlq_env["payload"][k] for k in ("source_topic", "attempts", "failure_class", "failure_reason")}, indent=2
        )
    )

    original = json.loads(dlq_env["payload"]["original_message"])  # replay the dead letter once the service is healthy
    ValidatingProducer(SETTINGS.kafka_bootstrap, "booking-service").publish(
        "booking.requested", original, key=pid, flush=True
    )
    wait_for(lambda: reservation(rid, "PENDING"), "the replayed request to succeed", 60)
