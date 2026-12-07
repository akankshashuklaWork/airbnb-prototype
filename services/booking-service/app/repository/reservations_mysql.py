"""MySQL ReservationRepository for booking_db (US-19 part 2a).

`save_outcome` is ONE transaction: processed_events marker, reservation, history row and outbox row commit together or
not at all. The UNIQUE key on reservations.idempotency_key is a second guard behind the marker. Verified against a real
MySQL by tests/test_worker_mysql.py (evidence: docs/evidence/S6/).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime
from typing import Any

import pymysql
from platform_kit import mark_processed
from pymysql.cursors import DictCursor

from ..config import BOOKING_DB_NAME, Settings
from .base import RepositoryUnavailable, TransactionConflict
from .reservations import Outcome

_DUPLICATE_KEY = 1062
_CONFLICT_CODES = (1205, 1213)  # lock wait timeout, deadlock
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
                ssl_disabled=True,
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
            if exc.args and exc.args[0] in _CONFLICT_CODES:
                raise TransactionConflict(str(exc)) from exc  # not an outage: running the transaction again is the cure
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

    # --- reads (US-20 part A) ----------------------------------------------------------------------------------
    def get_reservation(self, reservation_id: str) -> dict[str, Any] | None:
        with self._transaction() as cur:
            cur.execute("SELECT * FROM reservations WHERE reservation_id = %s", (reservation_id,))
            return cur.fetchone()

    def get_history(self, reservation_id: str) -> list[dict[str, Any]]:
        with self._transaction() as cur:
            cur.execute(
                "SELECT from_status, to_status, changed_by, reason, changed_at FROM reservation_status_history "
                "WHERE reservation_id = %s ORDER BY changed_at, history_id",
                (reservation_id,),
            )
            return list(cur.fetchall())

    def list_by_guest(
        self, guest_id: str, statuses: list[str] | None, upcoming: bool | None, today: date, limit: int, offset: int
    ) -> tuple[list[dict[str, Any]], int]:
        where, args = ["guest_id = %s"], [guest_id]
        self._add_statuses(where, args, statuses)
        if upcoming is True:
            where.append("check_out > %s")
            args.append(today)
        elif upcoming is False:
            where.append("check_out <= %s")
            args.append(today)
        return self._page(where, args, "booking_datetime DESC, reservation_id", limit, offset)

    def list_by_property(
        self,
        property_id: str,
        statuses: list[str] | None,
        date_from: date | None,
        date_to: date | None,
        limit: int,
        offset: int,
    ) -> tuple[list[dict[str, Any]], int]:
        where, args = ["property_id = %s"], [property_id]
        self._add_statuses(where, args, statuses)
        if date_from:
            where.append("check_out > %s")  # the stay ends after the window opens...
            args.append(date_from)
        if date_to:
            where.append("check_in < %s")  # ...and starts before it closes
            args.append(date_to)
        return self._page(where, args, "check_in, reservation_id", limit, offset)

    def list_by_host(
        self, host_id: str, statuses: list[str] | None, limit: int, offset: int
    ) -> tuple[list[dict[str, Any]], int]:
        where, args = ["host_id = %s"], [host_id]
        self._add_statuses(where, args, statuses)
        return self._page(where, args, "booking_datetime, reservation_id", limit, offset)

    @staticmethod
    def _add_statuses(where: list[str], args: list[Any], statuses: list[str] | None) -> None:
        if statuses:  # values are checked against the status enum by the request model; they still go in as parameters
            where.append(f"status IN ({', '.join(['%s'] * len(statuses))})")
            args.extend(statuses)

    def _page(
        self, where: list[str], args: list[Any], order: str, limit: int, offset: int
    ) -> tuple[list[dict[str, Any]], int]:
        clause = " AND ".join(where)
        with self._transaction() as cur:
            cur.execute(f"SELECT COUNT(*) AS n FROM reservations WHERE {clause}", args)
            total = int(cur.fetchone()["n"])
            cur.execute(
                f"SELECT * FROM reservations WHERE {clause} ORDER BY {order} LIMIT %s OFFSET %s", [*args, limit, offset]
            )
            return list(cur.fetchall()), total

    @contextmanager
    def transaction(self) -> Iterator[_MySQLTx]:
        """One MySQL transaction for a host action (see ReservationTx)."""
        with self._transaction() as cur:
            # Host actions lock several rows. READ COMMITTED takes no gap locks, so two of them can only ever collide on
            # the rows they really touch (the default REPEATABLE READ also locks the ranges they scanned).
            cur.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            yield _MySQLTx(cur)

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

    def save_ai_approval(self, task_id: str, approval_id: str, decision: str, property_id: str, decided_by: str,
                         decided_at: datetime) -> None:
        with self._transaction() as cur:
            cur.execute(
                "INSERT INTO ai_approvals (task_id, approval_id, decision, recommended_property_id, decided_by, decided_at)"
                " VALUES (%s,%s,%s,%s,%s,%s) ON DUPLICATE KEY UPDATE"
                " approval_id=IF(VALUES(decided_at)>=decided_at, VALUES(approval_id), approval_id),"
                " decision=IF(VALUES(decided_at)>=decided_at, VALUES(decision), decision),"
                " recommended_property_id=IF(VALUES(decided_at)>=decided_at, VALUES(recommended_property_id),"
                " recommended_property_id),"
                " decided_by=IF(VALUES(decided_at)>=decided_at, VALUES(decided_by), decided_by),"
                " decided_at=GREATEST(decided_at, VALUES(decided_at))",
                (task_id, approval_id, decision, property_id, decided_by, decided_at.replace(tzinfo=None)),
            )

    def ping(self) -> None:
        with self._transaction() as cur:
            cur.execute("SELECT 1")


class _AlreadyThere(Exception):
    """The reservation id or idempotency key exists: a duplicate that slipped past the marker (should not happen)."""


class _MySQLTx:
    def __init__(self, cur: Any) -> None:
        self._cur = cur

    def lock(self, reservation_id: str) -> dict[str, Any] | None:
        self._cur.execute("SELECT * FROM reservations WHERE reservation_id = %s FOR UPDATE", (reservation_id,))
        return self._cur.fetchone()

    def lock_overlapping_pending(
        self, property_id: str, check_in: date, check_out: date, exclude_reservation_id: str
    ) -> list[dict[str, Any]]:
        # Step 1, no locks: which reservations could overlap. Step 2: lock exactly those rows through the PRIMARY key,
        # in key order, and look at their status again under the lock. Two transactions then always take row locks in the
        # same order and through the same index, which is what prevents them waiting on each other in a circle.
        self._cur.execute(
            "SELECT reservation_id FROM reservations WHERE property_id = %s AND status = 'PENDING' "
            "AND check_in < %s AND check_out > %s AND reservation_id <> %s ORDER BY reservation_id",
            (property_id, check_out, check_in, exclude_reservation_id),
        )
        ids = [r["reservation_id"] for r in self._cur.fetchall()]
        if not ids:
            return []
        self._cur.execute(
            f"SELECT * FROM reservations WHERE reservation_id IN ({', '.join(['%s'] * len(ids))}) "
            "ORDER BY reservation_id FOR UPDATE",
            ids,
        )
        return [r for r in self._cur.fetchall() if r["status"] == "PENDING"]

    def set_status(
        self,
        reservation_id: str,
        to_status: str,
        *,
        changed_by: str,
        reason: str | None,
        trace_id: str,
        cancelled_by: str | None = None,
        cancellation_reason: str | None = None,
    ) -> int:
        self._cur.execute("SELECT status FROM reservations WHERE reservation_id = %s", (reservation_id,))
        from_status = self._cur.fetchone()["status"]
        self._cur.execute(
            "UPDATE reservations SET status = %s, row_version = row_version + 1, cancelled_by = %s, "
            "cancellation_reason = %s WHERE reservation_id = %s",
            (to_status, cancelled_by, cancellation_reason, reservation_id),
        )
        self._cur.execute(
            "INSERT INTO reservation_status_history (reservation_id, from_status, to_status, changed_by, reason, trace_id) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (reservation_id, from_status, to_status, changed_by, reason, trace_id),
        )
        self._cur.execute("SELECT row_version FROM reservations WHERE reservation_id = %s", (reservation_id,))
        return int(self._cur.fetchone()["row_version"])

    def add_event(self, topic: str, key: str, envelope: dict[str, Any]) -> None:
        self._cur.execute(
            "INSERT INTO outbox_events (topic, msg_key, envelope) VALUES (%s, %s, %s)", (topic, key, json.dumps(envelope))
        )
