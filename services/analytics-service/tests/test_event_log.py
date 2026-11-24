"""US-24 part 1 tests: the event logger stores every message once, dead letters and broken messages included.

No Kafka or Mongo needed here (fakes). The real-broker and real-Mongo checks are in test_event_log_real.py.
"""
from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

pytest.importorskip("pymongo")

from app.logger.event_log import DUPLICATE, STORED, EventLogWriter, build_row  # noqa: E402
from event_contracts import sample_envelope  # noqa: E402
from platform_kit import ConsumerRunner, build_dlq_envelope  # noqa: E402
from pymongo.errors import DuplicateKeyError  # noqa: E402

NOW = datetime(2026, 11, 24, 12, 0, 0, tzinfo=UTC)


class Msg:
    def __init__(self, topic, value, partition=0, offset=0):
        self._t, self._v, self._p, self._o = topic, value, partition, offset

    topic = lambda self: self._t  # noqa: E731
    value = lambda self: self._v  # noqa: E731
    partition = lambda self: self._p  # noqa: E731
    offset = lambda self: self._o  # noqa: E731
    error = lambda self: None  # noqa: E731


def raw(event_type="property.viewed", **over):
    return json.dumps(sample_envelope(event_type, **over)).encode()


def raw_dlq():
    env = build_dlq_envelope(source_topic="property.viewed", partition=0, offset=4, consumer_group="g", attempts=3,
                             failure_class="TRANSIENT_EXHAUSTED", failure_reason="boom", raw_value=b"x", actor_id="svc-x")
    return json.dumps(env).encode()


class FakeLog:
    """insert_one with the same unique (idempotency_key, topic) rule as the real index."""

    def __init__(self):
        self.rows, self.fail = [], False

    def insert_one(self, row):
        if self.fail:
            raise RuntimeError("mongo is down")
        if any((r["idempotency_key"], r["topic"]) == (row["idempotency_key"], row["topic"]) for r in self.rows):
            raise DuplicateKeyError("dup")
        self.rows.append(row)


def writer():
    log = FakeLog()
    return EventLogWriter(log, clock=lambda: NOW), log


def test_a_valid_message_becomes_one_row_with_its_envelope_fields_and_position():
    w, log = writer()
    assert w.process(Msg("property.viewed", raw(), partition=2, offset=7)) == STORED
    [row] = log.rows
    got = (row["topic"], row["partition"], row["offset"], row["malformed"], row["is_dlq"])
    assert got == ("property.viewed", 2, 7, False, False)
    assert row["trace_id"].startswith("trace-") and row["payload"]["property_id"] and isinstance(row["timestamp"], datetime)


def test_the_same_message_delivered_twice_is_still_one_row():
    w, log = writer()
    m = Msg("property.viewed", raw())
    assert (w.process(m), w.process(m)) == (STORED, DUPLICATE) and len(log.rows) == 1 and w.stats[DUPLICATE] == 1


def test_the_same_key_on_two_different_topics_is_two_rows():
    w, log = writer()
    env = sample_envelope("property.viewed")
    w.process(Msg("property.viewed", json.dumps(env).encode()))
    w.process(Msg("property.updated", json.dumps({**env, "event_type": "property.updated"}).encode()))
    assert len(log.rows) == 2


def test_a_dead_letter_is_stored_and_flagged():
    w, log = writer()
    w.process(Msg("property.viewed.dlq", raw_dlq()))
    assert log.rows[0]["is_dlq"] is True and log.rows[0]["malformed"] is False


@pytest.mark.parametrize("value", [b"not json", b"[1,2]", b'{"trace_id": "t"}', b"", None])
def test_a_broken_message_is_kept_flagged_not_dropped(value):
    w, log = writer()
    assert w.process(Msg("booking.requested", value, partition=1, offset=5)) == STORED
    row = log.rows[0]
    assert row["malformed"] is True and row["idempotency_key"] == "raw-booking.requested-1-5" and row["trace_id"] is None


def test_a_redelivered_broken_message_is_not_stored_twice():
    w, log = writer()
    m = Msg("booking.requested", b"junk", offset=3)
    assert (w.process(m), w.process(m)) == (STORED, DUPLICATE) and len(log.rows) == 1


def test_a_bad_timestamp_falls_back_to_the_receive_time():
    value = json.dumps({**sample_envelope("property.viewed"), "timestamp": "yesterday"})
    row = build_row("property.viewed", 0, 0, value, NOW)
    assert row["timestamp"] == NOW and row["malformed"] is False


def test_a_mongo_failure_raises_so_the_offset_is_not_committed():
    w, log = writer()
    log.fail = True
    consumer = FakeConsumer([Msg("property.viewed", raw())])
    with pytest.raises(RuntimeError):
        ConsumerRunner("x", "analytics-logger", ["property.viewed"], w, consumer=consumer).run(lambda: False)
    assert consumer.commits == []


def test_the_runner_commits_each_offset_only_after_its_row_is_stored():
    w, log = writer()
    consumer = FakeConsumer([
        Msg("property.viewed", raw(idempotency_key="a"), offset=0),
        Msg("property.viewed", raw(idempotency_key="b"), offset=1),
    ])
    runner = ConsumerRunner("x", "analytics-logger", ["property.viewed"], w, consumer=consumer)
    assert runner.run(lambda: False, max_messages=2) == 2 and consumer.commits == [0, 1] and len(log.rows) == 2


class FakeConsumer:
    def __init__(self, msgs):
        self.msgs, self.commits = list(msgs), []

    def subscribe(self, topics, on_assign=None):
        pass

    def poll(self, _t):
        return self.msgs.pop(0) if self.msgs else None

    def commit(self, message, asynchronous):
        self.commits.append(message.offset())
