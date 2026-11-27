"""US-06 part 2 / REQ-USR-03: the user-counter worker keeps guests.saved_properties_count right, against a REAL MySQL
(user_db). Kafka messages are stood in for by FakeMessage here; test_user_counter_with_real_kafka does the full round
trip (needs RUN_INTEGRATION=1 and the compose stack, like CI's integration job).

    .venv/bin/python -m pytest tests/integration/test_user_counter.py -v
"""
from __future__ import annotations

import importlib.util
import json
import os
import threading
import time
import uuid
from pathlib import Path

import pytest

pymysql = pytest.importorskip("pymysql")

from event_contracts import make_envelope, validate_envelope  # noqa: E402
from platform_kit import Outcome  # noqa: E402
from platform_kit.steplog import StepLogger  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "user_counter", Path(__file__).resolve().parents[2] / "workers" / "user-worker" / "user_counter.py")
worker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(worker)

DB = dict(host=os.environ.get("MYSQL_HOST", "127.0.0.1"), port=int(os.environ.get("MYSQL_PORT", "3307")),
          user="user_svc", password=os.environ.get("USER_DB_PASSWORD", "dev_user_pw"),
          database="user_db", autocommit=False, connect_timeout=3)
QUIET = StepLogger("test", sink=lambda record: None)
TOPIC = "property.saved"


def connect():
    return pymysql.connect(**DB)


@pytest.fixture(autouse=True)
def mysql_up():
    try:
        connect().close()
    except pymysql.err.OperationalError as exc:
        pytest.skip(f"MySQL not reachable: {exc}")


class FakeMessage:
    def __init__(self, envelope_or_raw, offset=0):
        raw = envelope_or_raw if isinstance(envelope_or_raw, (bytes, str)) else json.dumps(envelope_or_raw)
        self._value = raw.encode() if isinstance(raw, str) else raw
        self._offset = offset

    def topic(self): return TOPIC
    def partition(self): return 0
    def offset(self): return self._offset
    def key(self): return None
    def error(self): return None
    def value(self): return self._value


class Dlq:
    def __init__(self):
        self.records = []

    def __call__(self, topic, envelope):
        validate_envelope(envelope, topic)
        self.records.append((topic, envelope))


def new_guest() -> str:
    gid = f"guest-{uuid.uuid4()}"
    conn = connect()
    with conn.cursor() as cur:
        cur.execute("INSERT INTO guests (guest_id, first_name, last_name, email) VALUES (%s, 'Test', 'Guest', %s)",
                    (gid, f"{gid}@example.test"))
    conn.commit()
    conn.close()
    return gid


def count(gid: str) -> int:
    conn = connect()
    with conn.cursor() as cur:
        cur.execute("SELECT saved_properties_count FROM guests WHERE guest_id = %s", (gid,))
        n = cur.fetchone()[0]
    conn.close()
    return n


def markers(group: str, key: str) -> int:
    conn = connect()
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM processed_events WHERE consumer_group = %s AND idempotency_key = %s", (group, key))
        n = cur.fetchone()[0]
    conn.close()
    return n


def event(gid: str, pid: str, action: str = "saved", n: int = 1) -> dict:
    """Built exactly like property-service builds it (key format from kafka-event-contracts.md 3.2)."""
    return make_envelope(TOPIC, "property", pid, {"property_id": pid, "guest_id": gid, "action": action},
                         actor_id=gid, idempotency_key=f"{TOPIC}-{gid}-{pid}-{action}-{n}")


def processor(dlq=None, group=None):
    return worker.build_processor(connect, dlq or Dlq(), group=group or f"user-counter-test-{uuid.uuid4()}",
                                  step_logger=QUIET, sleep=lambda s: None)


def test_n_saves_give_n_and_unsaves_take_them_back():
    gid, proc = new_guest(), processor()
    pids = [f"property-{uuid.uuid4()}" for _ in range(5)]
    for i, pid in enumerate(pids):
        assert proc.process(FakeMessage(event(gid, pid), offset=i)) == Outcome.PROCESSED
    assert count(gid) == 5
    for pid in pids[:2]:
        proc.process(FakeMessage(event(gid, pid, "unsaved")))
    assert count(gid) == 3


def test_same_event_delivered_twice_counts_once():
    gid, proc = new_guest(), processor()
    ev = event(gid, f"property-{uuid.uuid4()}")
    outcomes = [proc.process(FakeMessage(ev)) for _ in range(2)]
    assert outcomes == [Outcome.PROCESSED, Outcome.DUPLICATE_SKIPPED] and count(gid) == 1
    assert markers(proc.group_id, ev["idempotency_key"]) == 1


def test_replaying_the_whole_history_changes_nothing():
    """A consumer reset to an old offset re-reads everything it already applied."""
    gid, proc = new_guest(), processor()
    pid_a, pid_b = f"property-{uuid.uuid4()}", f"property-{uuid.uuid4()}"
    history = [event(gid, pid_a), event(gid, pid_b), event(gid, pid_a, "unsaved"), event(gid, pid_a, "saved", 2)]
    for ev in history:
        proc.process(FakeMessage(ev))
    assert count(gid) == 2
    replay = [proc.process(FakeMessage(ev)) for ev in history]
    assert replay == [Outcome.DUPLICATE_SKIPPED] * 4 and count(gid) == 2


def test_two_workers_racing_on_one_event_still_count_it_once():
    """Both pass the quick is_done check; the marker inside the transaction lets only one of them change the counter."""
    gid = new_guest()
    ev, group = event(gid, f"property-{uuid.uuid4()}"), f"user-counter-test-{uuid.uuid4()}"
    results, start = [], threading.Barrier(10)

    def run():
        start.wait()
        results.append(worker.apply_saved(connect, ev, group))

    threads = [threading.Thread(target=run) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    assert sorted(results) == [False] * 9 + [True] and count(gid) == 1 and markers(group, ev["idempotency_key"]) == 1


def test_many_different_saves_for_one_guest_at_once_lose_no_update():
    gid, group = new_guest(), f"user-counter-test-{uuid.uuid4()}"
    events = [event(gid, f"property-{uuid.uuid4()}") for _ in range(20)]
    start = threading.Barrier(len(events))

    def run(ev):
        start.wait()
        worker.apply_saved(connect, ev, group)

    threads = [threading.Thread(target=run, args=(ev,)) for ev in events]
    for t in threads:
        t.start()
    for t in threads:
        t.join(10)
    assert count(gid) == 20


def test_unsave_never_takes_the_count_below_zero():
    gid, proc = new_guest(), processor()
    assert proc.process(FakeMessage(event(gid, f"property-{uuid.uuid4()}", "unsaved"))) == Outcome.PROCESSED
    assert count(gid) == 0


def test_unknown_guest_goes_to_dlq_and_is_not_marked_done():
    dlq, gid = Dlq(), f"guest-{uuid.uuid4()}"  # never inserted
    proc = processor(dlq)
    ev = event(gid, f"property-{uuid.uuid4()}")
    assert proc.process(FakeMessage(ev)) == Outcome.DLQ
    assert [t for t, _ in dlq.records] == ["property.saved.dlq"]
    payload = dlq.records[0][1]["payload"]
    assert payload["failure_class"] == "PERMANENT" and "GUEST_NOT_FOUND" in payload["failure_reason"]
    assert markers(proc.group_id, ev["idempotency_key"]) == 0  # rolled back with the failed write


@pytest.mark.parametrize("case", ["not-json", "action-not-in-contract"])
def test_invalid_messages_go_to_dlq_and_touch_no_counter(case):
    gid, dlq = new_guest(), Dlq()
    bad = event(gid, f"property-{uuid.uuid4()}")
    bad["payload"]["action"] = "liked"
    raw = b"not json" if case == "not-json" else bad
    assert processor(dlq).process(FakeMessage(raw)) == Outcome.DLQ
    assert len(dlq.records) == 1 and count(gid) == 0


@pytest.mark.integration
@pytest.mark.skipif(os.environ.get("RUN_INTEGRATION") != "1", reason="set RUN_INTEGRATION=1 with the compose stack running")
def test_user_counter_with_real_kafka():
    """Through the real broker: 3 saves, 1 unsave and a duplicate delivery -> count 2 within 5 s (REQ-USR-03)."""
    from platform_kit import ConsumerRunner, ValidatingProducer

    bootstrap = os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092")
    gid, group, dlq = new_guest(), f"user-counter-test-{uuid.uuid4()}", Dlq()
    runner = ConsumerRunner(bootstrap, group, [TOPIC], processor(dlq, group), auto_offset_reset="latest")
    runner.wait_for_assignment()
    producer = ValidatingProducer(bootstrap, "test")
    pids = [f"property-{uuid.uuid4()}" for _ in range(3)]
    events = [event(gid, pid) for pid in pids] + [event(gid, pids[0], "unsaved")]
    started = time.monotonic()
    for ev in events + [events[1]]:  # the last one is a duplicate delivery
        producer.publish(TOPIC, ev, key=ev["payload"]["property_id"], flush=True)
    handled = runner.run(lambda: time.monotonic() - started > 15, max_messages=len(events) + 1)
    elapsed = time.monotonic() - started
    runner.close()
    assert handled == 5 and count(gid) == 2 and dlq.records == []
    assert elapsed < 5, f"counter took {elapsed:.1f}s"
