"""Refresh property ratings from the review service's exact aggregate after review.created.

Run with the shared event-contracts and platform packages on PYTHONPATH. Environment: MYSQL_HOST,
MYSQL_PORT, PROPERTY_DB_PASSWORD, REVIEW_URL (http://127.0.0.1:8005), KAFKA_BOOTSTRAP.
The property update and event marker share a transaction; a failed summary read leaves both unchanged.
"""
from __future__ import annotations

import os
import signal
import threading
from collections.abc import Callable
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import httpx
import pymysql
from platform_kit import (
    ConsumerRunner,
    MessageProcessor,
    MySQLIdempotencyStore,
    PermanentError,
    StepLogger,
    TransientError,
    ValidatingProducer,
    mark_processed,
)

GROUP = "property-rating-updater"
SERVICE = "property-worker"
TOPICS = ["review.created"]
Connect = Callable[[], Any]
SummaryReader = Callable[[str, str], dict[str, Any]]


def connect() -> pymysql.connections.Connection:
    return pymysql.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"), port=int(os.getenv("MYSQL_PORT", "3307")),
        user="property_svc", password=os.getenv("PROPERTY_DB_PASSWORD", "dev_property_pw"),
        database="property_db", autocommit=False, connect_timeout=3, ssl_disabled=True,
    )


def summary_values(summary: Any) -> tuple[Decimal, int]:
    if not isinstance(summary, dict):
        raise TransientError("REVIEW_SUMMARY_INVALID")
    count, average = summary.get("count"), summary.get("average")
    if type(count) is not int or count < 1 or isinstance(average, bool) or not isinstance(average, (int, float, Decimal)):
        raise TransientError("REVIEW_SUMMARY_INVALID")
    rating = Decimal(str(average))
    if not rating.is_finite() or not Decimal(1) <= rating <= Decimal(5):
        raise TransientError("REVIEW_SUMMARY_INVALID")
    return rating.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), count


class HTTPSummaryReader:
    def __init__(self, review_url: str, *, client: httpx.Client | None = None, timeout: float = 2.0):
        self.url = review_url.rstrip("/") + "/reviews/byProperty"
        self.client = client
        self.timeout = timeout

    def __call__(self, property_id: str, trace_id: str) -> dict[str, Any]:
        try:
            if self.client is None:
                with httpx.Client() as client:
                    body = self._read(client, property_id, trace_id)
            else:
                body = self._read(self.client, property_id, trace_id)
        except (httpx.HTTPError, ValueError) as exc:
            raise TransientError("REVIEW_SUMMARY_UNAVAILABLE") from exc
        summary = body.get("summary") if isinstance(body, dict) else None
        summary_values(summary)
        return summary

    def _read(self, client: httpx.Client, property_id: str, trace_id: str) -> Any:
        response = client.post(
            self.url, json={"property_id": property_id, "page": 1, "page_size": 1},
            headers={"X-Trace-Id": trace_id}, timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()


def apply_review(connect: Connect, envelope: dict[str, Any], summary_reader: SummaryReader, group: str = GROUP) -> bool:
    """Serialize refreshes per property, fetching the current aggregate only after acquiring its lock."""
    property_id = envelope["payload"]["property_id"]
    conn = connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT property_id FROM properties WHERE property_id = %s FOR UPDATE", (property_id,))
            if cur.fetchone() is None:
                raise PermanentError(f"PROPERTY_NOT_FOUND: {property_id}")
            if not mark_processed(cur, group, envelope["idempotency_key"], envelope["trace_id"]):
                conn.rollback()
                return False
            # Stored rating is rounded. Reusing it in a running average permanently loses information.
            rating, count = summary_values(summary_reader(property_id, envelope["trace_id"]))
            cur.execute("UPDATE properties SET rating = %s, review_count = %s WHERE property_id = %s",
                        (rating, count, property_id))
        conn.commit()
        return True
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def build_processor(connect: Connect, summary_reader: SummaryReader,
                    dlq_publisher: Callable[[str, dict[str, Any]], None], *, group: str = GROUP,
                    step_logger: StepLogger | None = None,
                    sleep: Callable[[float], None] | None = None) -> MessageProcessor:
    return MessageProcessor(
        group_id=group, service_name=SERVICE,
        handler=lambda envelope, _msg: apply_review(connect, envelope, summary_reader, group),
        dedupe=MySQLIdempotencyStore(connect), dlq_publisher=dlq_publisher, step_logger=step_logger,
        record_after_success=False, **({"sleep": sleep} if sleep is not None else {}),
    )


def main() -> None:
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    bootstrap = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
    producer = ValidatingProducer(bootstrap, SERVICE)
    with httpx.Client() as client:
        reader = HTTPSummaryReader(os.getenv("REVIEW_URL", "http://127.0.0.1:8005"), client=client)
        processor = build_processor(connect, reader, lambda topic, env: producer.publish(topic, env, flush=True))
        runner = ConsumerRunner(bootstrap, GROUP, TOPICS, processor)
        try:
            runner.run(stop.is_set)
        finally:
            runner.close()


if __name__ == "__main__":
    main()
