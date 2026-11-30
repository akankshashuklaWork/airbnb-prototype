"""Consumer failure contract: validate -> dedupe -> bounded retry -> DLQ (R-6.14, R-6.15, R-10.3, R-10.4; ADR-004, ADR-014).

These tests use fakes, so they prove the LOGIC. The same behaviour against a real broker is proved by `make smoke`.
"""
from __future__ import annotations

import json

import pytest
from conftest import FakeDlq, FakeKafkaProducer, FakeMessage
from event_contracts import EnvelopeError, sample_envelope, validate_envelope
from platform_kit import (
    ConsumerRunner,
    InMemoryIdempotencyStore,
    MessageProcessor,
    Outcome,
    PermanentError,
    StepLogger,
    TransientError,
    ValidatingProducer,
    compute_backoff,
)

TOPIC = "booking.requested"


def msg_of(env: dict, offset: int = 0, partition: int = 0) -> FakeMessage:
    return FakeMessage(TOPIC, json.dumps(env), partition=partition, offset=offset)


def build(handler, dlq=None, **kw):
    sleeps: list[float] = []
    logs: list[dict] = []
    dlq = dlq or FakeDlq()
    proc = MessageProcessor(
        group_id="booking-worker", service_name="booking-worker", handler=handler,
        dedupe=kw.pop("dedupe", InMemoryIdempotencyStore()), dlq_publisher=dlq,
        step_logger=StepLogger("booking-worker", sink=logs.append),
        sleep=sleeps.append, rng=lambda: 0.5,  # rng 0.5 => zero jitter => exact 0.5 s / 1 s waits
        **kw,
    )
    return proc, dlq, sleeps, logs


# ------------------------------------------------------------------ happy path
def test_valid_message_is_handled_once_and_recorded():
    seen = []
    proc, dlq, sleeps, _ = build(lambda env, msg: seen.append(env["idempotency_key"]))
    env = sample_envelope("booking.requested")
    assert proc.process(msg_of(env)) == Outcome.PROCESSED
    assert seen == [env["idempotency_key"]] and dlq.records == [] and sleeps == []


# ---------------------------------------------------------- duplicate delivery
def test_duplicate_event_is_skipped_not_reprocessed():  # at-least-once delivery => duplicates happen (R-6.15)
    seen = []
    proc, dlq, _, logs = build(lambda env, msg: seen.append(1))
    env = sample_envelope("booking.requested")
    assert proc.process(msg_of(env, offset=0)) == Outcome.PROCESSED
    assert proc.process(msg_of(env, offset=1)) == Outcome.DUPLICATE_SKIPPED
    assert seen == [1] and dlq.records == []
    assert any(r["status"] == "DUPLICATE_SKIPPED" for r in logs)


def test_same_key_in_different_consumer_group_is_not_a_duplicate():
    store = InMemoryIdempotencyStore()
    env = sample_envelope("booking.requested")
    a, _, _, _ = build(lambda e, m: None, dedupe=store)
    a.process(msg_of(env))
    assert store.is_done("booking-worker", env["idempotency_key"])
    assert not store.is_done("analytics-logger", env["idempotency_key"])


# ------------------------------------------------------------ malformed => DLQ
@pytest.mark.parametrize("raw,code", [
    (b"this is not json {{{", "ENVELOPE_NOT_JSON"),
    (json.dumps({"event_type": "booking.requested"}).encode(), "ENVELOPE_SCHEMA"),
])
def test_malformed_message_goes_to_dlq_and_handler_never_runs(raw, code):
    called = []
    proc, dlq, _, _ = build(lambda e, m: called.append(1))
    assert proc.process(FakeMessage(TOPIC, raw, partition=2, offset=9)) == Outcome.DLQ
    assert called == []
    topic, record = dlq.records[0]
    assert topic == "booking.requested.dlq"
    assert record["payload"]["failure_reason"].startswith(code)
    assert record["payload"]["failure_class"] == "PERMANENT"
    assert (record["payload"]["source_partition"], record["payload"]["source_offset"]) == (2, 9)
    assert record["payload"]["original_message"] == raw.decode()
    assert proc.stats["REJECTED_ENVELOPE"] == 1


def test_dlq_keeps_the_original_trace_id_when_readable():  # R-10.4
    env = sample_envelope("booking.requested"); del env["payload"]["property_id"]   # invalid payload, readable trace_id
    proc, dlq, _, _ = build(lambda e, m: None)
    proc.process(msg_of(env))
    assert dlq.records[0][1]["trace_id"] == env["trace_id"]
    assert dlq.records[0][1]["payload"]["failure_reason"].startswith("PAYLOAD_INVALID")


def test_dlq_gets_a_fresh_trace_id_when_original_unreadable():
    proc, dlq, _, _ = build(lambda e, m: None)
    proc.process(FakeMessage(TOPIC, b"garbage"))
    assert dlq.records[0][1]["trace_id"].startswith("trace-unknown-")


# -------------------------------------------------------- transient => retries
def test_transient_failure_is_retried_then_succeeds():
    attempts = []

    def flaky(env, msg):
        attempts.append(1)
        if len(attempts) < 3:
            raise TransientError("db deadlock")

    proc, dlq, sleeps, _ = build(flaky)
    assert proc.process(msg_of(sample_envelope("booking.requested"))) == Outcome.PROCESSED
    assert len(attempts) == 3 and sleeps == [0.5, 1.0] and dlq.records == []
    assert proc.stats["RETRY"] == 2


def test_transient_failure_exhausts_exactly_three_attempts_then_dlq():
    attempts = []

    def always(env, msg):
        attempts.append(1)
        raise TransientError("property-service unavailable")

    proc, dlq, sleeps, _ = build(always)
    assert proc.process(msg_of(sample_envelope("booking.requested"))) == Outcome.DLQ
    assert len(attempts) == 3                 # bounded
    assert sleeps == [0.5, 1.0]               # 0.5 s then 1 s, no wait after the last attempt
    record = dlq.records[0][1]["payload"]
    assert record["failure_class"] == "TRANSIENT_EXHAUSTED" and record["attempts"] == 3
    assert "property-service unavailable" in record["failure_reason"]


def test_unexpected_exception_is_treated_as_transient_and_bounded():
    proc, dlq, _, _ = build(lambda e, m: 1 / 0)
    assert proc.process(msg_of(sample_envelope("booking.requested"))) == Outcome.DLQ
    assert dlq.records[0][1]["payload"]["attempts"] == 3
    assert "ZeroDivisionError" in dlq.records[0][1]["payload"]["failure_reason"]


def test_permanent_failure_is_not_retried():
    attempts = []

    def bad(env, msg):
        attempts.append(1)
        raise PermanentError("property does not exist")

    proc, dlq, sleeps, _ = build(bad)
    assert proc.process(msg_of(sample_envelope("booking.requested"))) == Outcome.DLQ
    assert len(attempts) == 1 and sleeps == []
    assert dlq.records[0][1]["payload"]["failure_class"] == "PERMANENT"


def test_poison_message_does_not_block_the_next_one():
    def handler(env, msg):
        if env["payload"]["property_id"] == "property-poison":
            raise TransientError("boom")

    proc, dlq, _, _ = build(handler)
    poison = sample_envelope("booking.requested", payload={**sample_envelope("booking.requested")["payload"], "property_id": "property-poison"})
    good = sample_envelope("booking.requested", idempotency_key="booking-request-good-0001")
    assert proc.process(msg_of(poison, offset=0)) == Outcome.DLQ
    assert proc.process(msg_of(good, offset=1)) == Outcome.PROCESSED
    assert len(dlq.records) == 1


def test_handler_that_records_idempotency_itself_is_not_double_recorded():
    """record_after_success=False is the MySQL mode: the handler inserts processed_events in its own transaction."""
    store = InMemoryIdempotencyStore()
    proc, _, _, _ = build(lambda e, m: None, dedupe=store, record_after_success=False)
    env = sample_envelope("booking.requested")
    proc.process(msg_of(env))
    assert not store.is_done("booking-worker", env["idempotency_key"])


# ------------------------------------------------ DLQ failure must stop commit
def test_if_dlq_write_fails_the_error_propagates_so_the_offset_is_not_committed():
    proc, _, _, _ = build(lambda e, m: None, dlq=FakeDlq(fail=True))
    with pytest.raises(RuntimeError):
        proc.process(FakeMessage(TOPIC, b"garbage"))


class FakeConsumer:
    def __init__(self, messages):
        self.messages, self.commits = list(messages), []

    def subscribe(self, topics, on_assign=None):
        pass

    def poll(self, timeout):
        return self.messages.pop(0) if self.messages else None

    def commit(self, message, asynchronous):
        self.commits.append(message.offset())


def test_offset_is_committed_only_after_processing():
    consumer = FakeConsumer([msg_of(sample_envelope("booking.requested"), offset=5)])
    proc, _, _, _ = build(lambda e, m: None)
    runner = ConsumerRunner("x", "booking-worker", [TOPIC], proc, consumer=consumer)
    assert runner.run(lambda: False, max_messages=1) == 1
    assert consumer.commits == [5]


def test_offset_not_committed_when_handling_crashes_before_the_dlq_is_written():
    consumer = FakeConsumer([FakeMessage(TOPIC, b"garbage", offset=7)])
    proc, _, _, _ = build(lambda e, m: None, dlq=FakeDlq(fail=True))
    runner = ConsumerRunner("x", "booking-worker", [TOPIC], proc, consumer=consumer)
    with pytest.raises(RuntimeError):
        runner.run(lambda: False, max_messages=1)
    assert consumer.commits == []          # Kafka will redeliver offset 7 after restart


class FailingCommitConsumer(FakeConsumer):
    def __init__(self, messages, failures):
        super().__init__(messages)
        self.failures = list(failures)

    def commit(self, message, asynchronous):
        if self.failures:
            raise self.failures.pop(0)
        super().commit(message, asynchronous)


def kafka_error(code, fatal=False):
    from confluent_kafka import KafkaError, KafkaException

    return KafkaException(KafkaError(code, "commit failed", fatal=fatal))


def test_a_non_fatal_commit_failure_does_not_stop_the_loop():
    from confluent_kafka import KafkaError

    first = sample_envelope("booking.requested", idempotency_key="commit-check-first")
    second = sample_envelope("booking.requested", idempotency_key="commit-check-second")
    consumer = FailingCommitConsumer([msg_of(first, offset=5), msg_of(second, offset=6)],
                                     [kafka_error(KafkaError.NOT_COORDINATOR)])
    seen = []
    proc, _, _, _ = build(lambda e, m: seen.append(e["idempotency_key"]))
    runner = ConsumerRunner("x", "booking-worker", [TOPIC], proc, consumer=consumer)
    assert runner.run(lambda: False, max_messages=2) == 2
    assert seen == [first["idempotency_key"], second["idempotency_key"]]
    assert consumer.commits == [6] and runner.commit_failures == 1


def test_a_message_redelivered_after_a_failed_commit_is_skipped_as_a_duplicate():
    from confluent_kafka import KafkaError

    envelope = sample_envelope("booking.requested")
    consumer = FailingCommitConsumer([msg_of(envelope, offset=5), msg_of(envelope, offset=5)],
                                     [kafka_error(KafkaError.REBALANCE_IN_PROGRESS)])
    seen = []
    proc, _, _, _ = build(lambda e, m: seen.append(e["idempotency_key"]))
    runner = ConsumerRunner("x", "booking-worker", [TOPIC], proc, consumer=consumer)
    assert runner.run(lambda: False, max_messages=2) == 2
    assert seen == [envelope["idempotency_key"]] and consumer.commits == [5]


def test_a_fatal_commit_failure_still_stops_the_loop():
    from confluent_kafka import KafkaError, KafkaException

    consumer = FailingCommitConsumer([msg_of(sample_envelope("booking.requested"), offset=5)],
                                     [kafka_error(KafkaError._FENCED, fatal=True)])
    proc, _, _, _ = build(lambda e, m: None)
    runner = ConsumerRunner("x", "booking-worker", [TOPIC], proc, consumer=consumer)
    with pytest.raises(KafkaException):
        runner.run(lambda: False, max_messages=1)
    assert consumer.commits == [] and runner.commit_failures == 0


# ------------------------------------------------------------------- backoff
def test_backoff_schedule_and_jitter_bounds():
    assert compute_backoff(1, rng=lambda: 0.5) == 0.5
    assert compute_backoff(2, rng=lambda: 0.5) == 1.0
    assert compute_backoff(3, rng=lambda: 0.5) == 2.0
    assert compute_backoff(9, rng=lambda: 0.5) == 2.0           # clamps to the last step
    assert 0.4 <= compute_backoff(1, rng=lambda: 0.0) <= compute_backoff(1, rng=lambda: 1.0) <= 0.6
    with pytest.raises(ValueError):
        compute_backoff(0)


# ------------------------------------------------------------------ producer
def test_producer_validates_before_sending_and_sets_key_and_headers():
    fake = FakeKafkaProducer()
    producer = ValidatingProducer("x", "booking-service", producer=fake)
    env = sample_envelope("booking.requested", payload={**sample_envelope("booking.requested")["payload"], "property_id": "property-42"})
    producer.publish(TOPIC, env, flush=True)
    sent = fake.produced[0]
    assert sent["key"] == b"property-42" and sent["headers"]["source_service"] == b"booking-service"
    assert validate_envelope(sent["value"], TOPIC)["idempotency_key"] == env["idempotency_key"]


def test_producer_rejects_invalid_envelope_and_sends_nothing():  # R-6.13 (before publishing)
    fake = FakeKafkaProducer()
    producer = ValidatingProducer("x", "booking-service", producer=fake)
    env = sample_envelope("booking.requested"); env["payload"]["check_out"] = env["payload"]["check_in"]
    with pytest.raises(EnvelopeError):
        producer.publish(TOPIC, env)
    assert fake.produced == []
