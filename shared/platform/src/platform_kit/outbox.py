"""Transactional-outbox relay (ADR-004, REQ-KAF-10, REQ-PROP-05).

A service writes its event into `outbox_events` in the SAME transaction as the business change. This relay then
publishes unpublished rows to Kafka and marks them published:

    BEGIN; SELECT ... WHERE published_at IS NULL ORDER BY id LIMIT n FOR UPDATE
    publish every row (key = msg_key, so one aggregate always lands on one partition) and wait for broker acks
    UPDATE ... SET published_at = NOW(3) WHERE id IN (...); COMMIT

Guarantees
* Nothing committed is lost: a row stays unpublished until Kafka has acknowledged it.
* At-least-once, not exactly-once: a crash after the acks but before COMMIT republishes those rows on restart.
  Consumers dedupe on the envelope's idempotency_key (processed_events), so duplicates are harmless.
* Order per aggregate: rows go out in id order. FOR UPDATE (not SKIP LOCKED) means a second relay on the same
  database waits instead of racing ahead, so a later event for a property can never overtake an earlier one.

Works with any DB-API connection (PyMySQL in the services); this module does not import a driver.
"""
from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from typing import Any, Protocol

from event_contracts import EnvelopeError, dlq_topic

from .dlq import build_dlq_envelope
from .errors import PublishError
from .steplog import StepLogger


class Publisher(Protocol):  # ValidatingProducer satisfies this
    def publish(self, topic: str, envelope: dict[str, Any], *, key: str | None = None, flush: bool = False) -> None: ...

    def flush(self, timeout: float = 10.0) -> None: ...


Connect = Callable[[], Any]  # returns a new DB-API connection with autocommit off


class OutboxRelay:
    def __init__(self, connect: Connect, publisher: Publisher, *, service: str, batch_size: int = 100,
                 logger: StepLogger | None = None) -> None:
        self._connect = connect
        self._publisher = publisher
        self._service = service
        self._batch_size = batch_size
        self._log = logger or StepLogger(service)

    def run_once(self) -> int:
        """Publish one batch. Returns how many rows were marked published (0 = nothing waiting).

        Raises PublishError if Kafka did not acknowledge; the transaction is rolled back, so the same rows are
        retried on the next call.
        """
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, topic, msg_key, envelope FROM outbox_events WHERE published_at IS NULL"
                    " ORDER BY id LIMIT %s FOR UPDATE", (self._batch_size,),
                )
                rows = [tuple(r.values()) if isinstance(r, dict) else tuple(r) for r in cur.fetchall()]
                if not rows:
                    conn.rollback()
                    return 0
                started = time.monotonic()
                for row_id, topic, msg_key, raw in rows:
                    self._publish_row(row_id, topic, msg_key, raw)
                self._publisher.flush()  # raises PublishError unless every message was acknowledged
                ids = [r[0] for r in rows]
                cur.execute(f"UPDATE outbox_events SET published_at = NOW(3) WHERE id IN ({', '.join(['%s'] * len(ids))})",
                            ids)
            conn.commit()
            self._log.log(trace_id=None, event_type="outbox.relay", status="PUBLISHED", rows=len(rows),
                          first_id=ids[0], last_id=ids[-1], latency_ms=round((time.monotonic() - started) * 1000, 1))
            return len(rows)
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _publish_row(self, row_id: int, topic: str, msg_key: str, raw: Any) -> None:
        envelope = json.loads(raw) if isinstance(raw, (str, bytes, bytearray)) else raw
        try:
            self._publisher.publish(topic, envelope, key=msg_key)
        except EnvelopeError as exc:
            # A row that no longer passes the contract would block the relay forever: park it in the DLQ instead.
            dlq = build_dlq_envelope(
                # Not read from Kafka, so there is no partition/offset: partition 0, offset = the outbox row id.
                source_topic=topic, partition=0, offset=row_id, consumer_group=f"{self._service}-outbox-relay",
                attempts=1, failure_class="PERMANENT", failure_reason=f"{exc.code}: {exc.message}",
                raw_value=json.dumps(envelope), actor_id=self._service,
            )
            self._publisher.publish(dlq_topic(topic), dlq, key=msg_key)
            self._log.log(trace_id=envelope.get("trace_id"), event_type=topic, status="OUTBOX_ROW_TO_DLQ",
                          error=exc.code, outbox_id=row_id)

    def run_forever(self, *, idle_sleep: float = 0.2, error_sleep: float = 2.0,
                    stop: threading.Event | None = None) -> None:
        """Loop until `stop` is set. Kafka or MySQL outages are logged and retried; no row is ever skipped."""
        stop = stop or threading.Event()
        while not stop.is_set():
            try:
                published = self.run_once()
            except PublishError as exc:
                self._log.log(trace_id=None, event_type="outbox.relay", status="KAFKA_UNAVAILABLE", error=str(exc))
                stop.wait(error_sleep)
                continue
            except Exception as exc:  # noqa: BLE001 - e.g. database down: keep the relay alive and retry
                self._log.log(trace_id=None, event_type="outbox.relay", status="ERROR", error=repr(exc))
                stop.wait(error_sleep)
                continue
            if published < self._batch_size:
                stop.wait(idle_sleep)  # caught up: poll gently; a full batch means more may be waiting


def mark_processed(cur: Any, consumer_group: str, idempotency_key: str, trace_id: str) -> bool:
    """Record that a consumer handled an event, INSIDE the caller's business transaction (ADR-004).

    Returns False if it was already recorded (a duplicate delivery): the caller should then roll back and skip.
    Uses the `processed_events` table that every service schema has.
    """
    cur.execute(
        "INSERT IGNORE INTO processed_events (consumer_group, idempotency_key, trace_id) VALUES (%s, %s, %s)",
        (consumer_group, idempotency_key, trace_id),
    )
    return cur.rowcount == 1


class MySQLIdempotencyStore:
    """`IdempotencyStore` backed by `processed_events`, for consumers that do not write MySQL themselves.

    Consumers that DO write MySQL should call `mark_processed` inside their own transaction instead, so the business
    write and the marker commit together.
    """

    def __init__(self, connect: Connect) -> None:
        self._connect = connect

    def is_done(self, consumer_group: str, idempotency_key: str) -> bool:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 FROM processed_events WHERE consumer_group = %s AND idempotency_key = %s",
                            (consumer_group, idempotency_key))
                return cur.fetchone() is not None
        finally:
            conn.close()

    def mark_done(self, consumer_group: str, idempotency_key: str, trace_id: str) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                mark_processed(cur, consumer_group, idempotency_key, trace_id)
            conn.commit()
        finally:
            conn.close()
