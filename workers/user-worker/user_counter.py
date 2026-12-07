"""user-worker: the `user-counter` consumer group (US-06 part 2, REQ-USR-03).

Keeps user_db.guests.saved_properties_count in step with property.saved events written by property-service.
Each event is applied in ONE MySQL transaction that both records its idempotency_key in processed_events and changes
the counter, so a duplicate delivery or a replay from an old offset never counts twice (ADR-004).

    PYTHONPATH=shared/event-contracts/src:shared/platform/src .venv/bin/python workers/user-worker/user_counter.py

Env: MYSQL_HOST (127.0.0.1), MYSQL_PORT (3307), USER_DB_PASSWORD, KAFKA_BOOTSTRAP (localhost:9092).
Stop with Ctrl+C: the offset is committed only after an event is fully handled, so nothing is lost.
"""
from __future__ import annotations

import os
import signal
from collections.abc import Callable
from typing import Any

import pymysql
from platform_kit import (
    ConsumerRunner,
    MessageProcessor,
    MySQLIdempotencyStore,
    PermanentError,
    StepLogger,
    ValidatingProducer,
    mark_processed,
)

GROUP = "user-counter"
SERVICE = "user-worker"
TOPICS = ["property.saved"]  # booking.approved / booking.cancelled join this group with their own stories

Connect = Callable[[], Any]


def connect() -> pymysql.connections.Connection:
    env = os.environ
    return pymysql.connect(
        host=env.get("MYSQL_HOST", "127.0.0.1"), port=int(env.get("MYSQL_PORT", "3307")), user="user_svc",
        password=env.get("USER_DB_PASSWORD", "dev_user_pw"), database="user_db", autocommit=False, connect_timeout=3,
        ssl_disabled=True,
    )


def apply_saved(connect: Connect, envelope: dict[str, Any], group: str = GROUP) -> bool:
    """Apply one property.saved event. Returns False when it was already applied (nothing changes).

    The guest row is locked, so events for the same guest arriving at once are applied one after another and no
    update is lost. An unsave can never take the counter below 0.
    """
    payload = envelope["payload"]
    conn = connect()
    try:
        with conn.cursor() as cur:
            if not mark_processed(cur, group, envelope["idempotency_key"], envelope["trace_id"]):
                conn.rollback()
                return False
            cur.execute("SELECT saved_properties_count FROM guests WHERE guest_id = %s FOR UPDATE", (payload["guest_id"],))
            row = cur.fetchone()
            if row is None:  # rolled back with the marker, so the event is not recorded as done
                raise PermanentError(f"GUEST_NOT_FOUND: {payload['guest_id']}")
            count = row[0] + 1 if payload["action"] == "saved" else max(row[0] - 1, 0)
            cur.execute("UPDATE guests SET saved_properties_count = %s WHERE guest_id = %s", (count, payload["guest_id"]))
        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def build_processor(connect: Connect, dlq_publisher: Callable[[str, dict[str, Any]], None], *, group: str = GROUP,
                    step_logger: StepLogger | None = None, sleep: Callable[[float], None] | None = None) -> MessageProcessor:
    """The marker is written inside apply_saved's transaction, so the processor must not write it again."""
    extra = {"sleep": sleep} if sleep else {}
    return MessageProcessor(
        group_id=group, service_name=SERVICE, handler=lambda envelope, _msg: apply_saved(connect, envelope, group),
        dedupe=MySQLIdempotencyStore(connect), dlq_publisher=dlq_publisher, step_logger=step_logger,
        record_after_success=False, **extra,
    )


def main() -> None:
    stopping = False

    def stop(*_: Any) -> None:
        nonlocal stopping
        stopping = True

    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, stop)
    bootstrap = os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092")
    producer = ValidatingProducer(bootstrap, SERVICE)  # only for <topic>.dlq records
    processor = build_processor(connect, lambda topic, env: producer.publish(topic, env, flush=True))
    runner = ConsumerRunner(bootstrap, GROUP, TOPICS, processor)
    try:
        runner.run(lambda: stopping)
    finally:
        runner.close()


if __name__ == "__main__":
    main()
