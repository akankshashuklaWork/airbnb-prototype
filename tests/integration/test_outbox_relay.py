"""US-14 outbox relay against a REAL MySQL (property_db.outbox_events). Kafka is replaced by a recording publisher,
so these tests prove the database side: nothing lost, nothing marked before Kafka acks, order kept, crash-safe.
The real-broker round trip is test_relay_to_real_kafka (needs RUN_INTEGRATION=1 and the compose stack).

    .venv/bin/python -m pytest tests/integration/test_outbox_relay.py -v
"""
from __future__ import annotations

import json
import os
import threading
import uuid

import pytest

pymysql = pytest.importorskip("pymysql")

from event_contracts import make_envelope, validate_envelope  # noqa: E402
from platform_kit import MySQLIdempotencyStore, OutboxRelay, PublishError, mark_processed  # noqa: E402
from platform_kit.steplog import StepLogger  # noqa: E402

DB = dict(host=os.environ.get("MYSQL_HOST", "127.0.0.1"), port=int(os.environ.get("MYSQL_PORT", "3307")),
          user="property_svc", password=os.environ.get("PROPERTY_DB_PASSWORD", "dev_property_pw"),
          database="property_db", autocommit=False, connect_timeout=3)
QUIET = StepLogger("test", sink=lambda record: None)


def connect():
    return pymysql.connect(**DB)


@pytest.fixture(autouse=True)
def clean_outbox():
    try:
        conn = connect()
    except pymysql.err.OperationalError as exc:
        pytest.skip(f"MySQL not reachable: {exc}")
    with conn.cursor() as cur:  # earlier rows (e.g. from US-11 tests) are marked published so each test starts empty
        cur.execute("UPDATE outbox_events SET published_at = NOW(3) WHERE published_at IS NULL")
    conn.commit()
    conn.close()


class RecordingPublisher:
    """Stands in for ValidatingProducer: validates like it, keeps what was sent, can be told to fail the flush."""

    def __init__(self, fail_flush: bool = False):
        self.sent: list[tuple[str, str, dict]] = []
        self.fail_flush = fail_flush

    def publish(self, topic, envelope, *, key=None, flush=False):
        validate_envelope(envelope, topic)
        self.sent.append((topic, key, envelope))

    def flush(self, timeout=10.0):
        if self.fail_flush:
            raise PublishError("1 message(s) undelivered; delivery errors: ['broker down']")


def write_events(pid: str, versions, *, commit=True, envelope_override=None):
    """What property-service does: insert outbox rows inside a transaction."""
    conn = connect()
    with conn.cursor() as cur:
        for v in versions:
            env = envelope_override or make_envelope(
                "property.updated", "property", pid,
                {"property_id": pid, "host_id": "host-x", "city": "San Jose", "changed_fields": ["title"],
                 "row_version": v}, actor_id="host-x", idempotency_key=f"property.updated-{pid}-v{v}")
            cur.execute("INSERT INTO outbox_events (topic, msg_key, envelope) VALUES (%s, %s, %s)",
                        ("property.updated", pid, json.dumps(env)))
    conn.commit() if commit else conn.rollback()
    conn.close()


def unpublished(pid):
    conn = connect()
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM outbox_events WHERE msg_key = %s AND published_at IS NULL", (pid,))
        n = cur.fetchone()[0]
    conn.close()
    return n


def versions_sent(pub, pid):
    return [e["payload"]["row_version"] for _, key, e in pub.sent if key == pid]


def test_publishes_committed_rows_in_order_and_marks_them():
    pid = f"property-{uuid.uuid4()}"
    write_events(pid, [1, 2, 3])
    pub = RecordingPublisher()
    assert OutboxRelay(connect, pub, service="test", logger=QUIET).run_once() == 3
    assert versions_sent(pub, pid) == [1, 2, 3] and unpublished(pid) == 0
    assert OutboxRelay(connect, pub, service="test", logger=QUIET).run_once() == 0  # nothing published twice


def test_rolled_back_change_is_never_published():
    pid = f"property-{uuid.uuid4()}"
    write_events(pid, [1], commit=False)
    pub = RecordingPublisher()
    OutboxRelay(connect, pub, service="test", logger=QUIET).run_once()
    assert versions_sent(pub, pid) == []


def test_kafka_down_marks_nothing_and_next_run_publishes_everything():
    pid = f"property-{uuid.uuid4()}"
    write_events(pid, [1, 2])
    with pytest.raises(PublishError):
        OutboxRelay(connect, RecordingPublisher(fail_flush=True), service="test", logger=QUIET).run_once()
    assert unpublished(pid) == 2  # rolled back: still waiting
    pub = RecordingPublisher()
    OutboxRelay(connect, pub, service="test", logger=QUIET).run_once()
    assert versions_sent(pub, pid) == [1, 2] and unpublished(pid) == 0


def test_crash_after_publish_before_commit_republishes_once_more_and_consumer_dedupes():
    """The at-least-once window: Kafka got the rows, then the relay died before COMMIT."""
    pid = f"property-{uuid.uuid4()}"
    write_events(pid, [1])
    first = RecordingPublisher()

    class Crash(Exception):
        pass

    def crash_on_flush(timeout=10.0):
        raise Crash("relay process killed after broker ack, before COMMIT")

    first.flush = crash_on_flush
    with pytest.raises(Crash):
        OutboxRelay(connect, first, service="test", logger=QUIET).run_once()
    restarted = RecordingPublisher()
    OutboxRelay(connect, restarted, service="test", logger=QUIET).run_once()
    delivered = [e for _, key, e in first.sent + restarted.sent if key == pid]
    assert len(delivered) == 2 and unpublished(pid) == 0  # published twice, as documented

    conn = connect()  # an idempotent consumer handles it once
    with conn.cursor() as cur:
        handled = [mark_processed(cur, "test-consumer", e["idempotency_key"], e["trace_id"]) for e in delivered]
    conn.rollback()
    conn.close()
    assert handled == [True, False]


def test_relay_survives_restart_mid_run():
    """REQ-KAF-10: stop the relay while rows keep arriving, start a new one, and nothing committed is missing."""
    pid = f"property-{uuid.uuid4()}"
    pub = RecordingPublisher()
    stop = threading.Event()
    relay = threading.Thread(target=OutboxRelay(connect, pub, service="test", batch_size=5, logger=QUIET).run_forever,
                             kwargs={"idle_sleep": 0.01, "stop": stop})
    relay.start()
    write_events(pid, range(1, 21))
    stop.set()
    relay.join(5)
    write_events(pid, range(21, 41))  # written while no relay runs
    stop2 = threading.Event()
    relay2 = threading.Thread(target=OutboxRelay(connect, pub, service="test", batch_size=5, logger=QUIET).run_forever,
                              kwargs={"idle_sleep": 0.01, "stop": stop2})
    relay2.start()
    for _ in range(200):
        if unpublished(pid) == 0:
            break
        threading.Event().wait(0.02)
    stop2.set()
    relay2.join(5)
    sent = versions_sent(pub, pid)
    assert sorted(set(sent)) == list(range(1, 41))  # every committed event went out
    assert sent == sorted(sent)  # and in order for this property


def test_two_relays_at_once_still_publish_each_row_once_and_in_order():
    """FOR UPDATE makes a second relay wait for the first one's batch instead of racing past it."""
    pid = f"property-{uuid.uuid4()}"
    write_events(pid, range(1, 201))
    pub, lock = RecordingPublisher(), threading.Lock()
    record = pub.publish

    def thread_safe_publish(*args, **kwargs):  # two relay threads share one recorder
        with lock:
            record(*args, **kwargs)

    pub.publish = thread_safe_publish
    stops = [threading.Event(), threading.Event()]
    relays = [threading.Thread(target=OutboxRelay(connect, pub, service=f"r{i}", batch_size=7, logger=QUIET).run_forever,
                               kwargs={"idle_sleep": 0.01, "stop": stops[i]}) for i in range(2)]
    for r in relays:
        r.start()
    for _ in range(500):
        if unpublished(pid) == 0:
            break
        threading.Event().wait(0.02)
    for s, r in zip(stops, relays, strict=True):
        s.set()
        r.join(5)
    assert versions_sent(pub, pid) == list(range(1, 201))  # each exactly once, in order


def test_invalid_row_goes_to_dlq_instead_of_blocking_the_relay():
    pid = f"property-{uuid.uuid4()}"
    bad = make_envelope("property.updated", "property", pid, {"property_id": pid}, actor_id="host-x",
                        idempotency_key=f"property.updated-{pid}-bad")  # payload misses required fields
    write_events(pid, [0], envelope_override=bad)
    write_events(pid, [1])
    pub = RecordingPublisher()
    assert OutboxRelay(connect, pub, service="test", logger=QUIET).run_once() == 2
    topics = [t for t, key, _ in pub.sent if key == pid]
    assert topics == ["property.updated.dlq", "property.updated"] and unpublished(pid) == 0
    dlq = next(e for t, key, e in pub.sent if t.endswith(".dlq") and key == pid)
    assert dlq["payload"]["failure_class"] == "PERMANENT" and dlq["payload"]["failure_reason"].startswith("PAYLOAD")


def test_mysql_idempotency_store():
    store, key = MySQLIdempotencyStore(connect), f"k-{uuid.uuid4()}"
    assert not store.is_done("test-consumer", key)
    store.mark_done("test-consumer", key, "trace-0000000000000")
    store.mark_done("test-consumer", key, "trace-0000000000000")  # duplicate is harmless
    assert store.is_done("test-consumer", key) and not store.is_done("other-group", key)


@pytest.mark.integration
@pytest.mark.skipif(os.environ.get("RUN_INTEGRATION") != "1", reason="set RUN_INTEGRATION=1 with the compose stack running")
def test_relay_to_real_kafka():
    from confluent_kafka import Consumer
    from platform_kit import ValidatingProducer

    pid = f"property-{uuid.uuid4()}"
    write_events(pid, [1, 2])
    bootstrap = os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092")
    OutboxRelay(connect, ValidatingProducer(bootstrap, "test"), service="test", logger=QUIET).run_once()
    consumer = Consumer({"bootstrap.servers": bootstrap, "group.id": f"test-{uuid.uuid4()}",
                         "auto.offset.reset": "earliest"})
    consumer.subscribe(["property.updated"])
    got = []
    for _ in range(60):
        msg = consumer.poll(0.5)
        if msg is not None and not msg.error() and msg.key() == pid.encode():
            got.append(json.loads(msg.value())["payload"]["row_version"])
        if len(got) == 2:
            break
    consumer.close()
    assert got == [1, 2] and unpublished(pid) == 0
