"""US-22 / core challenge #2: Kafka consumer failure and recovery of the booking-worker, on REAL PROCESSES.

The worker is a real OS process (`app.worker.run`, via the harness crash_worker.py), the property-service is a real
process, MySQL and Kafka are real. Processes are killed with SIGKILL, die by `os._exit` at a precise moment, or are
stopped with SIGTERM; then a new worker starts and the test checks that every request was processed EXACTLY ONCE: one
reservation, one history row, one outbox row, one processed_events row, and the consumer group's committed offsets
reached the end of the topic.

Failure BEFORE the database write: nothing was saved and the offset was not committed, so the message is redelivered
and handled for the first time. Failure AFTER the write but before the offset commit: the row exists, the offset was
not committed, so the message is redelivered and the worker recognises it (processed_events) and only commits the offset.

Needs `make up && make topics`. Run from the repo root:
    .venv/bin/python -m pytest services/booking-service/tests/test_recovery.py -v -s
-s prints the evidence (offsets before and after, counts, retry logs).
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
from app.config import Settings
from app.repository.base import RepositoryUnavailable
from app.repository.reservations_mysql import MySQLReservationRepository
from event_contracts import make_envelope
from platform_kit import ValidatingProducer
from test_approve_e2e import CREATED, GUEST_PREFIX, TODAY, approve, booking_api, ledger, pending
from test_e2e import HOST, ROOT, PropertyService, db, make_property, read_topic, token, wait_for
from test_e2e import SETTINGS as E2E_SETTINGS

HARNESS = Path(__file__).resolve().parent / "crash_worker.py"
TOPIC = "booking.requested"
GROUPS: list[str] = []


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
    for needed in (TOPIC, f"{TOPIC}.dlq", "booking.pending"):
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
    for group in GROUPS:
        db("DELETE FROM processed_events WHERE consumer_group = %s", (group,))
    for pid in CREATED:
        db("DELETE FROM outbox_events WHERE msg_key = %s", (pid,))


@pytest.fixture(scope="module")
def settings(property_service) -> Settings:
    return Settings(**{**E2E_SETTINGS.__dict__, "property_service_url": property_service.url})


# ----------------------------------------------------------------------------------------------------------- helpers
class WorkerProcess:
    """A real booking-worker OS process; stdout (its step log) goes to a file kept as evidence."""

    def __init__(self, settings: Settings, group: str, label: str, **fault) -> None:
        self.label = label
        self.log_path = Path(tempfile.mkdtemp()) / f"{label}.log"
        env = {
            **os.environ,
            "KAFKA_BOOTSTRAP": settings.kafka_bootstrap,
            "PROPERTY_SERVICE_URL": settings.property_service_url,
            "JWT_SECRET": settings.jwt_secret,
            "MYSQL_HOST": settings.mysql_host,
            "MYSQL_PORT": str(settings.mysql_port),
            "BOOKING_WORKER_GROUP": group,
            "PYTHONUNBUFFERED": "1",
            "PYTHONPATH": ":".join(
                str(ROOT / p) for p in ("shared/event-contracts/src", "shared/platform/src", "shared/api-contract/src")
            ),
            **{k.upper(): str(v) for k, v in fault.items()},
        }
        self._log = self.log_path.open("w")
        self.proc = subprocess.Popen(
            [sys.executable, str(HARNESS)],
            cwd=ROOT / "services/booking-service",
            env=env,
            stdout=self._log,
            stderr=subprocess.STDOUT,
        )

    def kill(self) -> int:
        self.proc.send_signal(signal.SIGKILL)
        return self.proc.wait(timeout=10)

    def terminate(self) -> int:
        self.proc.send_signal(signal.SIGTERM)
        return self.proc.wait(timeout=30)

    def wait(self, timeout: float = 60) -> int:
        return self.proc.wait(timeout=timeout)

    def stop(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=30)
        self._log.close()

    def log(self) -> str:
        return self.log_path.read_text()  # the child writes straight to this file; nothing to flush here

    def steps(self, status: str) -> list[dict]:
        out = []
        for line in self.log().splitlines():
            if line.startswith("{") and f'"status":"{status}"' in line:
                out.append(json.loads(line))
        return out


def consumer_group_offsets(group: str) -> dict[int, tuple[int, int]]:
    """{partition: (committed offset, end offset)} of booking.requested for this group."""
    from confluent_kafka import Consumer, TopicPartition

    consumer = Consumer({"bootstrap.servers": E2E_SETTINGS.kafka_bootstrap, "group.id": group, "enable.auto.commit": False})
    try:
        parts = sorted(consumer.list_topics(TOPIC, timeout=10).topics[TOPIC].partitions)
        committed = consumer.committed([TopicPartition(TOPIC, p) for p in parts], timeout=10)
        out = {}
        for p, c in zip(parts, committed, strict=True):
            end = consumer.get_watermark_offsets(TopicPartition(TOPIC, p), timeout=10)[1]
            out[p] = (c.offset if c.offset >= 0 else 0, end)
        return out
    finally:
        consumer.close()


def pin_group_to_the_end(group: str) -> None:
    """Make a NEW consumer group start at the end of the topic, so it only sees the messages this test publishes."""
    from confluent_kafka import Consumer, TopicPartition

    consumer = Consumer({"bootstrap.servers": E2E_SETTINGS.kafka_bootstrap, "group.id": group, "enable.auto.commit": False})
    try:
        parts = sorted(consumer.list_topics(TOPIC, timeout=10).topics[TOPIC].partitions)
        ends = [
            TopicPartition(TOPIC, p, consumer.get_watermark_offsets(TopicPartition(TOPIC, p), timeout=10)[1]) for p in parts
        ]
        consumer.commit(offsets=ends, asynchronous=False)
    finally:
        consumer.close()


def lag(group: str) -> int:
    return sum(end - committed for committed, end in consumer_group_offsets(group).values())


def committed_total(group: str) -> int:
    return sum(committed for committed, _ in consumer_group_offsets(group).values())


def new_group() -> str:
    group = f"it-recovery-{uuid.uuid4().hex[:8]}"
    GROUPS.append(group)
    pin_group_to_the_end(group)
    return group


def request_envelopes(pid: str, count: int, tag: str) -> list[dict]:
    start = TODAY + timedelta(days=40)
    envs = []
    for i in range(count):
        rid = f"reservation-{uuid.uuid4()}"
        payload = {
            "reservation_id": rid,
            "property_id": pid,
            "guest_id": f"{GUEST_PREFIX}-{tag}{i}",
            "check_in": start.isoformat(),
            "check_out": (start + timedelta(days=2)).isoformat(),
            "guest_count": 2,
        }
        envs.append(
            make_envelope(
                "booking.requested",
                "reservation",
                rid,
                payload,
                actor_id=payload["guest_id"],
                idempotency_key=f"booking-request-{tag}-{uuid.uuid4()}",
                trace_id=f"trace-{uuid.uuid4()}",
            )
        )
    return envs


def publish(settings: Settings, pid: str, envs: list[dict]) -> None:
    producer = ValidatingProducer(settings.kafka_bootstrap, "booking-service")
    for env in envs:
        producer.publish(TOPIC, env, key=pid)  # one key: one partition, so offsets are easy to read
    producer.flush()


def new_property(property_service, *, instant: bool = False) -> str:
    pid = make_property(property_service, instant_book=instant)
    CREATED.append(pid)
    return pid


def saved(pid: str) -> int:
    return db("SELECT COUNT(*) AS n FROM reservations WHERE property_id=%s", (pid,))[0]["n"]


def evidence(title: str, **data) -> None:
    print(f"\nRECOVERY EVIDENCE: {title}")
    print(json.dumps(data, indent=2, default=str))


def assert_exactly_once(pid: str, envs: list[dict], group: str) -> dict:
    """Every request: ONE reservation, history row, outbox event and processed_events row; nothing dead-lettered."""
    rids = [e["payload"]["reservation_id"] for e in envs]
    keys = [e["idempotency_key"] for e in envs]
    assert saved(pid) == len(envs)
    for rid in rids:
        assert len(db("SELECT 1 FROM reservations WHERE reservation_id=%s", (rid,))) == 1
        assert len(db("SELECT 1 FROM reservation_status_history WHERE reservation_id=%s", (rid,))) == 1
    assert len(db("SELECT 1 FROM outbox_events WHERE msg_key=%s", (pid,))) == len(envs)
    done = db("SELECT idempotency_key FROM processed_events WHERE consumer_group=%s", (group,))
    assert sorted(r["idempotency_key"] for r in done) == sorted(keys)
    dead = [
        r
        for r in read_topic(f"{TOPIC}.dlq")
        if any(rid in str(r[0].get("payload", {}).get("original_message", "")) for rid in rids)
    ]
    assert dead == [], "nothing may be dead-lettered"
    return {
        "requests": len(envs),
        "reservations": saved(pid),
        "history_rows": len(envs),
        "outbox_rows": len(envs),
        "processed_events_rows": len(done),
        "dead_letters": 0,
    }


# ----------------------------------------------------------------------------------------------------------- tests
def test_killing_the_worker_mid_stream_and_restarting_loses_and_duplicates_nothing(stack, settings, property_service):
    """REQ-BOOK-06 / R-13.2: events are in Kafka, the worker is killed (SIGKILL) part-way, a new worker finishes the job."""
    group, pid = new_group(), new_property(property_service)
    envs = request_envelopes(pid, 120, "k")
    publish(settings, pid, envs)  # the events are in Kafka before any worker exists
    before = consumer_group_offsets(group)

    first = WorkerProcess(settings, group, "worker-1", slow_ms=25)
    try:
        wait_for(lambda: saved(pid) >= 25, "the first worker to get through some of the messages", 60)
        exit_code = first.kill()  # kill -9: no cleanup, no goodbye
        killed_at = time.time()
    finally:
        first.stop()
    done_at_kill, after_kill = saved(pid), consumer_group_offsets(group)
    assert exit_code == -signal.SIGKILL and 0 < done_at_kill < 120, "the worker must die part-way through"
    assert lag(group) > 0 and sum(end for _, end in after_kill.values()) == sum(
        end for _, end in before.values()
    )  # events still in Kafka

    second = WorkerProcess(settings, group, "worker-2")
    try:
        wait_for(lambda: saved(pid) == 120 and lag(group) == 0, "the restarted worker to finish", 90)
        summary = assert_exactly_once(pid, envs, group)
    finally:
        second.stop()
    evidence(
        "worker killed with SIGKILL mid-stream, then restarted",
        requests_in_kafka=120,
        committed_before_start=before,
        reservations_saved_when_killed=done_at_kill,
        offsets_after_kill=after_kill,
        offsets_after_recovery=consumer_group_offsets(group),
        final_lag=lag(group),
        **summary,
        processed_by_first_worker=len(first.steps("PROCESSED")),
        processed_by_restarted_worker=len(second.steps("PROCESSED")),
        duplicate_skips_in_restarted_worker=len(second.steps("DUPLICATE_SKIPPED")),
        seconds_from_kill_to_all_done=round(time.time() - killed_at, 1),
    )
    # A crashed worker keeps its partitions until its session times out. With the configured 10 s the whole recovery
    # takes under 40 s; with Kafka's own default (45 s) it could not have, so this also guards the setting.
    assert time.time() - killed_at < 40
    assert lag(group) == 0


@pytest.mark.parametrize("crash_at", ["before_write", "after_write"])
def test_a_crash_before_or_after_the_database_write_is_recovered_exactly_once(stack, settings, property_service, crash_at):
    """R-13.2, failure before vs after the DB write, shown: the 5th message kills the worker at the chosen moment."""
    group, pid = new_group(), new_property(property_service)
    envs = request_envelopes(pid, 12, crash_at[:3])
    publish(settings, pid, envs)
    start = committed_total(group)

    crashing = WorkerProcess(settings, group, f"crash-{crash_at}", crash_at=crash_at, crash_on_nth=5)
    try:
        assert crashing.wait(timeout=60) == 137  # the process really died
    finally:
        crashing.stop()
    fifth = envs[4]
    saved_at_crash = saved(pid)
    marker = db(
        "SELECT 1 FROM processed_events WHERE consumer_group=%s AND idempotency_key=%s", (group, fifth["idempotency_key"])
    )
    committed_at_crash = committed_total(group) - start
    if crash_at == "before_write":
        assert saved_at_crash == 4 and not marker  # the 5th was never written
    else:
        assert saved_at_crash == 5 and marker  # the 5th IS in the database (with its processed marker)...
    assert committed_at_crash == 4  # ...but in neither case was its offset committed: Kafka will redeliver it

    restarted = WorkerProcess(settings, group, f"restart-after-{crash_at}")
    try:
        wait_for(lambda: saved(pid) == 12 and lag(group) == 0, "the restarted worker to finish", 60)
        summary = assert_exactly_once(pid, envs, group)
        skips = restarted.steps("DUPLICATE_SKIPPED")
    finally:
        restarted.stop()
    if crash_at == "before_write":
        assert skips == []  # the 5th had never been handled, so it is simply handled now
    else:
        assert [s["idempotency_key"] for s in skips] == [
            fifth["idempotency_key"]
        ]  # recognised, skipped, only the offset committed
    evidence(
        f"worker died {crash_at.replace('_', ' ')} on message 5",
        requests_in_kafka=12,
        reservations_saved_at_crash=saved_at_crash,
        fifth_has_processed_marker=bool(marker),
        offsets_committed_by_crashed_worker=committed_at_crash,
        offsets_after_recovery=consumer_group_offsets(group),
        duplicate_skips_after_restart=[s["idempotency_key"] for s in skips],
        **summary,
    )


def test_a_crash_between_holding_the_nights_and_saving_keeps_the_hold_and_the_restart_confirms_once(
    stack, settings, property_service
):
    """Instant-book: RESERVE succeeded, the process died before saving. The hold stays; the redelivery goes on; one stay."""
    group, pid = new_group(), new_property(property_service, instant=True)
    (env,) = request_envelopes(pid, 1, "ib")
    publish(settings, pid, [env])
    window = (TODAY + timedelta(days=40), TODAY + timedelta(days=42))

    crashing = WorkerProcess(settings, group, "crash-after-reserve", crash_at="before_write", crash_on_nth=1)
    try:
        assert crashing.wait(timeout=60) == 137
    finally:
        crashing.stop()
    view = httpx.post(
        f"{property_service.url}/properties/availability",
        timeout=5,
        json={"action": "QUERY", "property_id": pid, "start_date": window[0].isoformat(), "end_date": window[1].isoformat()},
    ).json()["data"]
    assert saved(pid) == 0 and view["is_available"] is False and len(view["reserved"]) == 1  # held, but not saved

    restarted = WorkerProcess(settings, group, "restart-instant")
    try:
        wait_for(lambda: saved(pid) == 1 and lag(group) == 0, "the restarted worker to confirm it", 60)
    finally:
        restarted.stop()
    row = db("SELECT status FROM reservations WHERE property_id=%s", (pid,))[0]
    final = ledger(property_service, pid, *window)
    assert row["status"] == "CONFIRMED" and len(final["reserved"]) == 1  # one stay, one hold: RESERVE was idempotent
    assert len(db("SELECT 1 FROM outbox_events WHERE msg_key=%s AND topic='booking.approved'", (pid,))) == 1
    evidence(
        "instant-book worker died after RESERVE, before the database write",
        held_after_crash=len(view["reserved"]),
        reservations_saved_after_crash=0,
        status_after_restart=row["status"],
        holds_after_restart=len(final["reserved"]),
        booking_approved_events=1,
    )


def test_a_graceful_stop_finishes_the_current_message_and_the_next_start_continues(stack, settings, property_service):
    group, pid = new_group(), new_property(property_service)
    envs = request_envelopes(pid, 100, "t")
    publish(settings, pid, envs)

    start = committed_total(group)
    first = WorkerProcess(settings, group, "worker-sigterm", slow_ms=25)
    try:
        wait_for(lambda: saved(pid) >= 15, "the worker to get going", 60)
        exit_code = first.terminate()  # SIGTERM: the worker finishes the message it is on, then exits
    finally:
        first.stop()
    at_stop = saved(pid)
    assert exit_code == 0 and 0 < at_stop < 100  # a clean exit, part-way through
    assert [line for line in first.log().splitlines() if line.startswith("{'")], "the final stats line was printed"
    assert committed_total(group) - start == at_stop  # every message it handled had its offset committed: no gap, no overlap

    second = WorkerProcess(settings, group, "worker-after-sigterm")
    try:
        wait_for(lambda: saved(pid) == 100 and lag(group) == 0, "the next worker to finish", 90)
        summary = assert_exactly_once(pid, envs, group)
    finally:
        second.stop()
    evidence("worker stopped with SIGTERM mid-stream, then restarted", exit_code=exit_code, saved_at_stop=at_stop, **summary)


def test_malformed_events_go_to_the_dead_letter_topic_and_never_block_the_good_ones(stack, settings, property_service):
    """REQ-REL-03 'malformed event': a poison message is dead-lettered with its position; the next one still runs."""
    group, pid = new_group(), new_property(property_service)
    marker = uuid.uuid4().hex
    (good,) = request_envelopes(pid, 1, "m")
    producer = ValidatingProducer(settings.kafka_bootstrap, "booking-service")
    raw = producer._producer  # a poison message has to bypass the validating producer on purpose
    raw.produce(TOPIC, value=f"this is not json {marker}".encode(), key=pid.encode())
    bad_envelope = {
        **good,
        "idempotency_key": f"booking-request-bad-{marker}",
        "payload": {"reservation_id": "reservation-bad"},
    }
    raw.produce(TOPIC, value=json.dumps(bad_envelope).encode(), key=pid.encode())
    raw.flush(10)
    publish(settings, pid, [good])
    start = committed_total(group)

    worker = WorkerProcess(settings, group, "worker-poison")
    try:
        wait_for(lambda: saved(pid) == 1 and lag(group) == 0, "the valid message after the poison ones", 60)
    finally:
        worker.stop()
    dead = [r for r in read_topic(f"{TOPIC}.dlq") if marker in str(r[0]["payload"].get("original_message", ""))]
    assert len(dead) == 2 and {d[0]["payload"]["failure_class"] for d in dead} == {"PERMANENT"}  # both parked, not retried
    assert committed_total(group) - start == 3  # the offsets moved past BOTH poison messages and the good one
    evidence(
        "two malformed messages, then a valid one",
        dead_letters=[
            {"offset": d[0]["payload"]["source_offset"], "reason": d[0]["payload"]["failure_reason"][:90]} for d in dead
        ],
        valid_message_saved=saved(pid),
        final_lag=lag(group),
    )


def test_a_reservation_can_be_rebuilt_from_its_history_after_a_restart(stack, settings, property_service):
    """REQ-BOOK-12: status and timeline reconstructed from reservation_status_history equal the reservation row."""
    pid = new_property(property_service)
    client = booking_api(stack, settings)
    pending_one = pending(stack, settings, pid, 100, 30)
    confirmed = pending(stack, settings, pid, 101, 50)
    declined = pending(stack, settings, pid, 102, 70)
    cancelled = pending(stack, settings, pid, 103, 90)
    assert approve(client, confirmed).status_code == 200
    assert (
        client.post(
            "/bookings/decline",
            json={"reservation_id": declined, "reason": "Closed"},
            headers={**token(HOST, "host"), "Idempotency-Key": f"h-{uuid.uuid4()}"},
        ).status_code
        == 200
    )
    assert approve(client, cancelled).status_code == 200
    assert (
        client.post(
            "/bookings/cancel",
            json={"reservation_id": cancelled, "reason": "Changed plans"},
            headers={**token(f"{GUEST_PREFIX}-103", "guest"), "Idempotency-Key": f"h-{uuid.uuid4()}"},
        ).status_code
        == 200
    )

    table = []
    for rid in (pending_one, confirmed, declined, cancelled):
        row = db("SELECT status, row_version, cancelled_by FROM reservations WHERE reservation_id=%s", (rid,))[0]
        history = db(
            "SELECT from_status, to_status, changed_by FROM reservation_status_history WHERE reservation_id=%s "
            "ORDER BY history_id",
            (rid,),
        )
        rebuilt = history[-1]["to_status"]  # the timeline replayed to its end
        chain = [h["to_status"] for h in history]
        assert rebuilt == row["status"]
        assert all(
            history[i]["from_status"] == history[i - 1]["to_status"] for i in range(1, len(history))
        )  # an unbroken chain
        assert row["row_version"] == len(history)  # one version per transition
        table.append(
            {"reservation": rid[-8:], "row_status": row["status"], "rebuilt_from_history": rebuilt, "timeline": chain}
        )
    evidence("reservations rebuilt from reservation_status_history", all_match=True, reservations=table)
