"""MySQL ReservationRepository for booking_db (US-19 part 2a).

`save_outcome` is ONE transaction: processed_events marker, reservation, history row and outbox row commit together or
not at all. The UNIQUE key on reservations.idempotency_key is a second guard behind the marker. Verified against a real
MySQL by tests/test_worker_mysql.py (evidence: docs/evidence/S6/).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Any

import pymysql
from platform_kit import mark_processed
from pymysql.cursors import DictCursor

from ..config import BOOKING_DB_NAME, Settings
from .base import RepositoryUnavailable
from .reservations import Outcome

_DUPLICATE_KEY = 1062
WORKER_ACTOR = "system-booking-worker"


class MySQLReservationRepository:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def connect(self) -> Any:
        """A new connection with autocommit off (also what the outbox relay needs)."""
        s = self._settings
        try:
            return pymysql.connect(
                host=s.mysql_host,
                port=s.mysql_port,
                user=s.mysql_user,
                password=s.mysql_password,
                database=BOOKING_DB_NAME,
                charset="utf8mb4",
                cursorclass=DictCursor,
                autocommit=False,
                connect_timeout=3,
            )
        except pymysql.err.OperationalError as exc:
            raise RepositoryUnavailable(str(exc)) from exc

    @contextmanager
    def _transaction(self) -> Iterator[Any]:
        conn = self.connect()
        try:
            with conn.cursor() as cur:
                yield cur
            conn.commit()
        except pymysql.err.OperationalError as exc:
            conn.rollback()
            raise RepositoryUnavailable(str(exc)) from exc
        except BaseException:
            conn.rollback()  # any failure leaves the database untouched
            raise
        finally:
            conn.close()

    def save_outcome(self, outcome: Outcome, consumer_group: str) -> bool:
        try:
            self._save(outcome, consumer_group)
        except _AlreadyThere:  # the transaction was rolled back, so nothing from this attempt remains
            return False
        return True

    def _save(self, outcome: Outcome, consumer_group: str) -> None:
        with self._transaction() as cur:
            if not mark_processed(cur, consumer_group, outcome.idempotency_key, outcome.trace_id):
                raise _AlreadyThere  # already handled (a duplicate delivery): roll back, write nothing
            try:
                cur.execute(
                    "INSERT INTO reservations (reservation_id, property_id, guest_id, host_id, check_in, check_out, "
                    "guest_count, price_breakdown, status, guest_message, idempotency_key, ai_task_id, trace_id) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (
                        outcome.reservation_id,
                        outcome.property_id,
                        outcome.guest_id,
                        outcome.host_id,
                        outcome.check_in,
                        outcome.check_out,
                        outcome.guest_count,
                        json.dumps(outcome.price_breakdown),
                        outcome.status,
                        outcome.guest_message,
                        outcome.idempotency_key,
                        outcome.ai_task_id,
                        outcome.trace_id,
                    ),
                )
            except pymysql.err.IntegrityError as exc:
                if exc.args and exc.args[0] == _DUPLICATE_KEY:
                    raise _AlreadyThere from exc
                raise
            cur.execute(
                "INSERT INTO reservation_status_history "
                "(reservation_id, from_status, to_status, changed_by, reason, trace_id)"
                " VALUES (%s, NULL, %s, %s, %s, %s)",
                (outcome.reservation_id, outcome.status, WORKER_ACTOR, outcome.reason, outcome.trace_id),
            )
            cur.execute(
                "INSERT INTO outbox_events (topic, msg_key, envelope) VALUES (%s,%s,%s)",
                (outcome.event_topic, outcome.property_id, json.dumps(outcome.event)),
            )

    def guest_has_overlapping_reservation(
        self, guest_id: str, property_id: str, check_in: date, check_out: date, idempotency_key: str
    ) -> bool:
        with self._transaction() as cur:
            cur.execute(
                "SELECT 1 FROM reservations WHERE guest_id=%s AND property_id=%s AND status IN ('PENDING','CONFIRMED') "
                "AND check_in < %s AND check_out > %s AND idempotency_key <> %s LIMIT 1",
                (guest_id, property_id, check_out, check_in, idempotency_key),
            )
            return cur.fetchone() is not None

    def has_ai_approval(self, task_id: str, property_id: str) -> bool:
        with self._transaction() as cur:
            cur.execute(
                "SELECT 1 FROM ai_approvals WHERE task_id=%s AND recommended_property_id=%s "
                "AND decision IN ('APPROVED_AS_IS','EDITED')",
                (task_id, property_id),
            )
            return cur.fetchone() is not None

    def ping(self) -> None:
        with self._transaction() as cur:
            cur.execute("SELECT 1")


class _AlreadyThere(Exception):
    """The reservation id or idempotency key exists: a duplicate that slipped past the marker (should not happen)."""
