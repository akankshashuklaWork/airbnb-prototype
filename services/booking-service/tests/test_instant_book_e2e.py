"""Instant-book END-TO-END on the REAL property-service ledger, real MySQL 8 and real Kafka.

    guest -> POST /bookings/request -> Kafka booking.requested -> booking-worker -> RESERVE on the real property-service
          -> reservation CONFIRMED (no host involved) -> outbox relay -> Kafka booking.approved / booking.rejected

REQ-BOOK-05 / core challenge #1, instant-book form: 50 requests for the same nights, exactly one CONFIRMED.
Skipped when MySQL
or Kafka is not reachable. Needs `make up && make topics`. Run from the repo root:
    .venv/bin/python -m pytest services/booking-service/tests/test_instant_book_e2e.py -v -s
"""

from __future__ import annotations

import json
import threading
import uuid
from datetime import timedelta

import pytest
from app.clients.property_client import HttpPropertyDirectory
from app.clients.service_token import make_service_token
from app.config import Settings
from app.domain.worker import BookingWorker
from app.repository.base import RepositoryUnavailable
from app.repository.reservations_mysql import MySQLReservationRepository
from app.worker.factory import build_processor
from event_contracts import make_envelope, validate_envelope
from platform_kit import ConsumerRunner, ValidatingProducer
from test_approve_e2e import CREATED, GUEST_PREFIX, TODAY, booking_api, ledger, overlapping_confirmed_pairs, relay, status_of
from test_e2e import HOST, PropertyService, db, make_property, read_topic, token, wait_for
from test_e2e import SETTINGS as E2E_SETTINGS

GROUP = f"it-instant-{uuid.uuid4().hex[:8]}"


@pytest.fixture(scope="module")
def stack():
    repo = MySQLReservationRepository(E2E_SETTINGS)
    try:
        repo.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable: {exc}")
    from confluent_kafka.admin import AdminClient

    try:
        topics = AdminClient({"bootstrap.servers": E2E_SETTINGS.kafka_bootstrap}).list_topics(timeout=4).topics
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"Kafka not reachable: {exc}")
    for needed in ("booking.requested", "booking.approved", "booking.rejected", "booking.requested.dlq"):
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
    db("DELETE FROM reservations WHERE guest_id LIKE %s", (f"{GUEST_PREFIX}%",))
    db("DELETE FROM processed_events WHERE consumer_group LIKE %s", ("it-instant-%",))
    db("DELETE FROM api_idempotency WHERE actor_id LIKE %s", (f"{GUEST_PREFIX}%",))
    for pid in CREATED:
        db("DELETE FROM outbox_events WHERE msg_key = %s", (pid,))


@pytest.fixture(scope="module")
def settings(property_service) -> Settings:
    return Settings(**{**E2E_SETTINGS.__dict__, "property_service_url": property_service.url})


class Workers:
    """N booking-worker consumers in ONE consumer group, like running `python -m app.worker.run` N times."""

    def __init__(self, stack, settings, n: int) -> None:
        self.stop = threading.Event()
        self.processors, self.runners, self.threads = [], [], []
        for _ in range(n):
            processor = build_processor(settings, group=GROUP, repo=stack)
            runner = ConsumerRunner(
                settings.kafka_bootstrap, GROUP, ["booking.requested"], processor, auto_offset_reset="latest"
            )
            runner.wait_for_assignment()  # join first, so nothing sent afterwards is missed
            thread = threading.Thread(target=runner.run, args=(self.stop.is_set,), daemon=True)
            thread.start()
            self.processors.append(processor)
            self.runners.append(runner)
            self.threads.append(thread)

    def close(self) -> None:
        self.stop.set()
        for t in self.threads:
            t.join(timeout=15)
        for r in self.runners:
            r.close()

    def count(self, outcome: str) -> int:
        return sum(p.stats[outcome] for p in self.processors)


@pytest.fixture
def one_worker(stack, settings):
    workers = Workers(stack, settings, 1)
    yield workers
    workers.close()


def instant_property(property_service) -> str:
    pid = make_property(property_service, instant_book=True)
    CREATED.append(pid)
    return pid


def requested(pid: str, guest_no: int, offset: int = 40, nights: int = 3) -> dict:
    rid = f"reservation-{uuid.uuid4()}"
    start = TODAY + timedelta(days=offset)
    payload = {
        "reservation_id": rid,
        "property_id": pid,
        "guest_id": f"{GUEST_PREFIX}-i{guest_no}",
        "check_in": start.isoformat(),
        "check_out": (start + timedelta(days=nights)).isoformat(),
        "guest_count": 2,
    }
    return make_envelope(
        "booking.requested",
        "reservation",
        rid,
        payload,
        actor_id=payload["guest_id"],
        idempotency_key=f"booking-request-instant-{uuid.uuid4()}",
        trace_id=f"trace-{uuid.uuid4()}",
    )


def window(offset: int, nights: int = 3):
    return TODAY + timedelta(days=offset), TODAY + timedelta(days=offset + nights)


def kafka_records(topic: str, pid: str) -> list[tuple[dict, str, int, int]]:
    return [r for r in read_topic(topic) if r[0].get("payload", {}).get("property_id") == pid]


# ---------------------------------------------------------------------------------------------------------------- tests
def test_a_guest_request_is_confirmed_with_no_host_and_booking_approved_reaches_kafka(
    stack, settings, property_service, one_worker
):
    pid = instant_property(property_service)
    start = TODAY + timedelta(days=40)
    r = booking_api(stack, settings).post(
        "/bookings/request",
        headers={**token(f"{GUEST_PREFIX}-i1", "guest"), "Idempotency-Key": f"i-{uuid.uuid4()}"},
        json={
            "property_id": pid,
            "check_in": start.isoformat(),
            "check_out": (start + timedelta(days=3)).isoformat(),
            "guest_count": 2,
        },
    )
    assert r.status_code == 202
    rid = r.json()["data"]["reservation_id"]

    wait_for(
        lambda: db("SELECT 1 FROM reservations WHERE reservation_id=%s AND status='CONFIRMED'", (rid,)),
        "an instant confirmation",
    )
    row = db("SELECT host_id, status, row_version FROM reservations WHERE reservation_id=%s", (rid,))[0]
    assert row["host_id"] == HOST and row["status"] == "CONFIRMED"  # nobody approved it
    after = ledger(property_service, pid, *window(40))
    assert after["is_available"] is False and len(after["reserved"]) == 1  # the REAL calendar holds the three nights

    assert relay(stack, settings) >= 1
    ((env, key, partition, offset),) = wait_for(lambda: kafka_records("booking.approved", pid), "booking.approved on Kafka")
    validate_envelope(env, "booking.approved")
    assert env["payload"]["approved_by"] == "system-instant-book" and env["payload"]["instant_book"] is True
    print(f"\nRAW KAFKA RECORD topic=booking.approved partition={partition} offset={offset} key={key}")
    print(json.dumps(env, indent=2))


def test_a_host_block_makes_the_instant_request_rejected_and_a_cancel_makes_the_dates_bookable_again(
    stack, settings, property_service, one_worker
):
    import httpx

    pid = instant_property(property_service)
    blocked = httpx.post(
        f"{property_service.url}/properties/availability",
        headers=token(HOST, "host"),
        timeout=5,
        json={
            "action": "BLOCK",
            "property_id": pid,
            "start_date": window(60)[0].isoformat(),
            "end_date": window(60)[1].isoformat(),
        },
    )
    assert blocked.status_code == 201
    producer = ValidatingProducer(settings.kafka_bootstrap, "booking-service")
    refused = requested(pid, 1, 60)
    producer.publish("booking.requested", refused, key=pid, flush=True)
    rid = refused["payload"]["reservation_id"]
    wait_for(lambda: db("SELECT 1 FROM reservations WHERE reservation_id=%s", (rid,)), "the worker's answer")
    assert status_of(rid) == "REJECTED"
    assert db("SELECT reason FROM reservation_status_history WHERE reservation_id=%s", (rid,)) == [
        {"reason": "DATES_UNAVAILABLE"}
    ]

    free = requested(pid, 2, 80)  # other dates: confirmed at once
    producer.publish("booking.requested", free, key=pid, flush=True)
    wait_for(
        lambda: db("SELECT 1 FROM reservations WHERE reservation_id=%s", (free["payload"]["reservation_id"],)),
        "the next answer",
    )
    assert status_of(free["payload"]["reservation_id"]) == "CONFIRMED"

    cancelled = booking_api(stack, settings).post(
        "/bookings/cancel",
        json={"reservation_id": free["payload"]["reservation_id"]},
        headers={**token(f"{GUEST_PREFIX}-i2", "guest"), "Idempotency-Key": f"i-{uuid.uuid4()}"},
    )
    assert cancelled.status_code == 200 and ledger(property_service, pid, *window(80))["is_available"] is True
    again = requested(pid, 3, 80)  # a different guest takes the very nights the cancellation freed
    producer.publish("booking.requested", again, key=pid, flush=True)
    wait_for(
        lambda: db("SELECT 1 FROM reservations WHERE reservation_id=%s", (again["payload"]["reservation_id"],)), "the answer"
    )
    assert status_of(again["payload"]["reservation_id"]) == "CONFIRMED"


@pytest.mark.parametrize("instances", [1, 3])
def test_fifty_requests_through_kafka_confirm_exactly_one(stack, settings, property_service, instances):
    """REQ-BOOK-05 end to end: 50 booking.requested messages for the same nights; one worker instance and then three."""
    workers = Workers(stack, settings, instances)
    try:
        pid = instant_property(property_service)
        producer = ValidatingProducer(settings.kafka_bootstrap, "booking-service")
        envs = [requested(pid, n) for n in range(50)]
        for env in envs:
            producer.publish("booking.requested", env, key=pid)  # same key: one partition, in order
        producer.flush()
        rids = [e["payload"]["reservation_id"] for e in envs]
        wait_for(lambda: len(db("SELECT 1 FROM reservations WHERE property_id=%s", (pid,))) == 50, "all 50 answers", 90)

        statuses = [status_of(r) for r in rids]
        assert statuses.count("CONFIRMED") == 1 and statuses.count("REJECTED") == 49, sorted(set(statuses))
        assert overlapping_confirmed_pairs(pid) == 0  # the self-join finds nothing
        reasons = db(
            "SELECT DISTINCT h.reason FROM reservation_status_history h JOIN reservations r USING (reservation_id) "
            "WHERE r.property_id=%s AND h.to_status='REJECTED'",
            (pid,),
        )
        assert reasons == [{"reason": "DATES_UNAVAILABLE"}]
        held = ledger(property_service, pid, *window(40))
        assert held["is_available"] is False and len(held["reserved"]) == 1  # the real calendar holds exactly one stay
        assert workers.count("PROCESSED") >= 50 and workers.count("DLQ") == 0

        relay(stack, settings)
        approved = wait_for(lambda: kafka_records("booking.approved", pid), "booking.approved")
        rejected = wait_for(
            lambda: len(kafka_records("booking.rejected", pid)) == 49 and kafka_records("booking.rejected", pid),
            "rejections",
        )
        assert len(approved) == 1 and len(rejected) == 49
        per_instance = [p.stats["PROCESSED"] for p in workers.processors]  # one instance gets them all: same Kafka key
        print(
            f"\n50 requests, {instances} worker instance(s): 1 CONFIRMED, 49 REJECTED; booking.approved offset "
            f"p{approved[0][2]}:{approved[0][3]}; per-instance counts {per_instance}"
        )
    finally:
        workers.close()


def test_fifty_handlers_in_parallel_against_the_real_ledger_confirm_exactly_one(stack, settings, property_service):
    """True parallelism (Kafka puts one key on one partition): 50 handlers at the same instant, each with its own client."""
    for _ in range(3):
        pid = instant_property(property_service)
        envs = [requested(pid, n) for n in range(50)]
        barrier, errors = threading.Barrier(50), []

        def go(env, pid=pid, barrier=barrier, errors=errors):
            # 30 s, not the product's 3 s: this test judges the ledger's guard, not how fast a small CI runner answers
            # 50 simultaneous calls (a slow answer is a TransientError, which the real processor retries; seen on CI)
            directory = HttpPropertyDirectory(
                settings.property_service_url,
                service_token=lambda: make_service_token(settings.jwt_secret),
                timeout=30.0,
            )
            try:
                barrier.wait()
                BookingWorker(stack, directory, GROUP, directory).handle(env)
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=go, args=(e,)) for e in envs]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=120)
        assert not errors, errors[:3]
        statuses = [status_of(e["payload"]["reservation_id"]) for e in envs]
        assert statuses.count("CONFIRMED") == 1 and statuses.count("REJECTED") == 49
        assert overlapping_confirmed_pairs(pid) == 0 and len(ledger(property_service, pid, *window(40))["reserved"]) == 1


def test_property_service_down_dead_letters_the_request_and_a_replay_confirms_it(
    stack, settings, property_service, one_worker
):
    pid = instant_property(property_service)
    env = requested(pid, 1, 100)
    rid = env["payload"]["reservation_id"]
    retries, dead = one_worker.count("RETRY"), one_worker.count("DLQ")
    property_service.stop()
    try:
        ValidatingProducer(settings.kafka_bootstrap, "booking-service").publish(
            "booking.requested", env, key=pid, flush=True
        )
        wait_for(lambda: one_worker.count("DLQ") > dead, "the dead letter", 60)
        assert one_worker.count("RETRY") - retries == 2 and not db(
            "SELECT 1 FROM reservations WHERE reservation_id=%s", (rid,)
        )
    finally:
        property_service.start()
    ValidatingProducer(settings.kafka_bootstrap, "booking-service").publish(
        "booking.requested", env, key=pid, flush=True
    )  # replay
    wait_for(
        lambda: db("SELECT 1 FROM reservations WHERE reservation_id=%s AND status='CONFIRMED'", (rid,)),
        "the replayed request",
        60,
    )
    assert len(ledger(property_service, pid, *window(100))["reserved"]) == 1
