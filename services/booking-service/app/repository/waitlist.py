from __future__ import annotations

import functools
import hashlib
import json
import time
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any, Protocol

import pymysql
from pymysql.cursors import DictCursor

from ..config import Settings
from .reservations_mysql import MySQLReservationRepository


class WaitlistAlreadyExists(Exception):
    pass


class WaitlistNotFound(Exception):
    pass


class WaitlistConflict(Exception):
    pass


class WaitlistIdempotencyConflict(Exception):
    pass


class WaitlistRepository(Protocol):
    def join(self, entry: dict[str, Any], envelope: dict[str, Any]) -> dict[str, Any]: ...
    def get(self, waitlist_id: str) -> dict[str, Any] | None: ...
    def by_guest(self, guest_id: str, page: int, page_size: int) -> dict[str, Any]: ...
    def leave(self, waitlist_id: str, guest_id: str) -> dict[str, Any]: ...
    def accept(
        self, waitlist_id: str, guest_id: str, key: str, now: datetime, envelope: dict[str, Any]
    ) -> dict[str, Any]: ...
    def property_lock(self, property_id: str): ...
    def claim_next(self, property_id: str, start_date, end_date, trigger_id: str, trace_id: str,
                   excluded: set[str]) -> dict[str, Any] | None: ...
    def offering_properties(self) -> list[str]: ...
    def offering(self, property_id: str) -> list[dict[str, Any]]: ...
    def mark_offered(self, waitlist_id: str, offer_id: str, expires_at: datetime,
                     envelope: dict[str, Any]) -> bool: ...
    def reset_offer(self, waitlist_id: str, offer_id: str) -> None: ...
    def claim_expired(self, now: datetime) -> list[dict[str, Any]]: ...
    def releasing(self) -> list[dict[str, Any]]: ...
    def finish_release(self, waitlist_id: str, offer_id: str, envelope: dict[str, Any] | None) -> dict[str, Any] | None: ...


_CONFLICT_CODES = (1205, 1213)  # lock wait timeout, deadlock
MAX_TX_ATTEMPTS = 4


def _retry_on_conflict(method):
    """Run a method that is one whole transaction again when MySQL picks it as a deadlock victim (or a lock wait times out).

    The victim is rolled back completely, so running it again is safe; concurrent claims on the same property are expected
    to collide now and then, and the same retry already protects the reservation code (see actions.py `_run`).
    """
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        for attempt in range(1, MAX_TX_ATTEMPTS + 1):
            try:
                return method(self, *args, **kwargs)
            except pymysql.err.OperationalError as exc:
                if not (exc.args and exc.args[0] in _CONFLICT_CODES) or attempt == MAX_TX_ATTEMPTS:
                    raise
                time.sleep(0.02 * attempt)
        raise AssertionError("unreachable")

    return wrapper


class MySQLWaitlistRepository:
    def __init__(self, settings: Settings):
        self._reservations = MySQLReservationRepository(settings)

    def connect(self):
        return self._reservations.connect()

    @contextmanager
    def _transaction(self):
        connection = self.connect()
        try:
            with connection.cursor(DictCursor) as cursor:
                yield cursor
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _outbox(cursor, topic: str, key: str, envelope: dict[str, Any]) -> None:
        cursor.execute(
            "INSERT INTO outbox_events (topic, msg_key, envelope) VALUES (%s, %s, %s)",
            (topic, key, json.dumps(envelope, separators=(",", ":"))),
        )

    @staticmethod
    def _entry(cursor, waitlist_id: str, *, lock: bool = False) -> dict[str, Any] | None:
        suffix = " FOR UPDATE" if lock else ""
        cursor.execute(f"SELECT * FROM waitlist_entries WHERE waitlist_id = %s{suffix}", (waitlist_id,))
        return cursor.fetchone()

    @_retry_on_conflict
    def join(self, entry: dict[str, Any], envelope: dict[str, Any]) -> dict[str, Any]:
        try:
            with self._transaction() as cursor:
                cursor.execute(
                    "INSERT INTO waitlist_entries "
                    "(waitlist_id, property_id, guest_id, check_in, check_out, guest_count, trace_id, status) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, 'WAITING')",
                    (
                        entry["waitlist_id"],
                        entry["property_id"],
                        entry["guest_id"],
                        entry["check_in"],
                        entry["check_out"],
                        entry["guest_count"],
                        entry["trace_id"],
                    ),
                )
                self._outbox(cursor, "waitlist.joined", entry["property_id"], envelope)
                cursor.execute(
                    "SELECT COUNT(*) AS ahead FROM waitlist_entries "
                    "WHERE property_id = %s AND check_in < %s AND check_out > %s "
                    "AND status IN ('WAITING', 'OFFERING', 'OFFERED', 'RELEASING') "
                    "AND (joined_at < (SELECT joined_at FROM waitlist_entries WHERE waitlist_id = %s) "
                    "OR (joined_at = (SELECT joined_at FROM waitlist_entries WHERE waitlist_id = %s) "
                    "AND waitlist_id < %s))",
                    (
                        entry["property_id"],
                        entry["check_out"],
                        entry["check_in"],
                        entry["waitlist_id"],
                        entry["waitlist_id"],
                        entry["waitlist_id"],
                    ),
                )
                ahead = int(cursor.fetchone()["ahead"])
                result = self._entry(cursor, entry["waitlist_id"])
                return {**result, "position": ahead + 1}
        except pymysql.err.IntegrityError as exc:
            if exc.args and exc.args[0] == 1062:
                raise WaitlistAlreadyExists(entry["property_id"]) from exc
            raise

    @_retry_on_conflict
    def by_guest(self, guest_id: str, page: int, page_size: int) -> dict[str, Any]:
        offset = (page - 1) * page_size
        with self._transaction() as cursor:
            cursor.execute("SELECT COUNT(*) AS total FROM waitlist_entries WHERE guest_id = %s", (guest_id,))
            total = int(cursor.fetchone()["total"])
            cursor.execute(
                "SELECT * FROM waitlist_entries WHERE guest_id = %s "
                "ORDER BY joined_at DESC, waitlist_id DESC LIMIT %s OFFSET %s",
                (guest_id, page_size, offset),
            )
            entries = list(cursor.fetchall())
        return {"entries": entries, "page": page, "page_size": page_size, "total": total}

    @_retry_on_conflict
    def get(self, waitlist_id: str) -> dict[str, Any] | None:
        with self._transaction() as cursor:
            return self._entry(cursor, waitlist_id)

    @_retry_on_conflict
    def leave(self, waitlist_id: str, guest_id: str) -> dict[str, Any]:
        with self._transaction() as cursor:
            entry = self._entry(cursor, waitlist_id, lock=True)
            if entry is None:
                raise WaitlistNotFound(waitlist_id)
            if entry["guest_id"] != guest_id:
                raise PermissionError(waitlist_id)
            status = entry["status"]
            if status == "WAITING":
                cursor.execute(
                    "UPDATE waitlist_entries SET status = 'LEFT' WHERE waitlist_id = %s AND status = 'WAITING'",
                    (waitlist_id,),
                )
            elif status in ("OFFERING", "OFFERED"):
                cursor.execute(
                    "UPDATE waitlist_entries SET status = 'RELEASING', offer_release_target = 'LEFT', "
                    "offer_release_reason = NULL WHERE waitlist_id = %s AND status = %s",
                    (waitlist_id, status),
                )
            elif status == "RELEASING" and entry.get("offer_release_target") == "LEFT":
                pass
            elif status in ("LEFT", "EXPIRED"):
                return entry
            else:
                raise WaitlistConflict(f"Cannot leave a waitlist entry in state {status}")
            return self._entry(cursor, waitlist_id)

    @_retry_on_conflict
    def accept(self, waitlist_id: str, guest_id: str, key: str, now: datetime,
               envelope: dict[str, Any]) -> dict[str, Any]:
        try:
            with self._transaction() as cursor:
                entry = self._entry(cursor, waitlist_id, lock=True)
                if entry is None:
                    raise WaitlistNotFound(waitlist_id)
                if entry["guest_id"] != guest_id:
                    raise PermissionError(waitlist_id)
                if entry["status"] == "ACCEPTED":
                    if entry.get("accept_idempotency_key") != key:
                        raise WaitlistConflict("This offer was already accepted with a different Idempotency-Key")
                    return entry
                if entry["status"] != "OFFERED":
                    raise WaitlistConflict(f"Cannot accept a waitlist entry in state {entry['status']}")
                expires_at = entry["offer_expires_at"]
                if expires_at.replace(tzinfo=UTC) <= now.astimezone(UTC):
                    cursor.execute(
                        "UPDATE waitlist_entries SET status = 'RELEASING', offer_release_target = 'EXPIRED', "
                        "offer_release_reason = 'OFFER_TIMEOUT' WHERE waitlist_id = %s AND status = 'OFFERED'",
                        (waitlist_id,),
                    )
                    return {**entry, "status": "RELEASING", "offer_release_target": "EXPIRED"}
                cursor.execute(
                    "UPDATE waitlist_entries SET status = 'ACCEPTED', accept_idempotency_key = %s, "
                    "accepted_at = %s WHERE waitlist_id = %s AND status = 'OFFERED'",
                    (key, now.replace(tzinfo=None), waitlist_id),
                )
                if cursor.rowcount != 1:
                    raise WaitlistConflict("The offer changed while it was being accepted")
                self._outbox(cursor, "booking.requested", entry["property_id"], envelope)
                return self._entry(cursor, waitlist_id)
        except pymysql.err.IntegrityError as exc:
            if exc.args and exc.args[0] == 1062:
                raise WaitlistIdempotencyConflict(key) from exc
            raise

    @contextmanager
    def property_lock(self, property_id: str):
        connection = self.connect()
        lock_name = "waitlist:" + hashlib.sha256(property_id.encode()).hexdigest()[:48]
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT GET_LOCK(%s, 10)", (lock_name,))
                acquired = cursor.fetchone()[0]
            if acquired != 1:
                raise TimeoutError(f"Could not acquire waitlist queue lock for {property_id}")
            yield
        finally:
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT RELEASE_LOCK(%s)", (lock_name,))
            finally:
                connection.close()

    @_retry_on_conflict
    def claim_next(self, property_id: str, start_date, end_date, trigger_id: str, trace_id: str,
                   excluded: set[str]) -> dict[str, Any] | None:
        with self._transaction() as cursor:
            filters = ""
            params: list[Any] = [property_id, end_date, start_date]
            if excluded:
                placeholders = ", ".join(["%s"] * len(excluded))
                filters = f" AND waitlist_id NOT IN ({placeholders})"
                params.extend(sorted(excluded))
            cursor.execute(
                "SELECT * FROM waitlist_entries WHERE property_id = %s AND status = 'WAITING' "
                "AND check_in < %s AND check_out > %s"
                + filters
                + " ORDER BY joined_at, waitlist_id LIMIT 1 FOR UPDATE",
                params,
            )
            entry = cursor.fetchone()
            if entry is None:
                return None
            offer_id = "reservation-" + str(uuid.uuid4())
            cursor.execute(
                "UPDATE waitlist_entries SET status = 'OFFERING', offer_reservation_id = %s, "
                "offer_triggered_by_reservation_id = %s, offer_trace_id = %s, "
                "offer_release_target = NULL, offer_release_reason = NULL "
                "WHERE waitlist_id = %s AND status = 'WAITING'",
                (offer_id, trigger_id, trace_id, entry["waitlist_id"]),
            )
            if cursor.rowcount != 1:
                return None
            return {**entry, "status": "OFFERING", "offer_reservation_id": offer_id,
                    "offer_triggered_by_reservation_id": trigger_id, "offer_trace_id": trace_id}

    @_retry_on_conflict
    def offering(self, property_id: str) -> list[dict[str, Any]]:
        with self._transaction() as cursor:
            cursor.execute(
                "SELECT * FROM waitlist_entries WHERE property_id = %s AND status = 'OFFERING' "
                "ORDER BY joined_at, waitlist_id",
                (property_id,),
            )
            return list(cursor.fetchall())

    @_retry_on_conflict
    def offering_properties(self) -> list[str]:
        with self._transaction() as cursor:
            cursor.execute("SELECT DISTINCT property_id FROM waitlist_entries WHERE status = 'OFFERING'")
            return [row["property_id"] for row in cursor.fetchall()]

    @_retry_on_conflict
    def mark_offered(self, waitlist_id: str, offer_id: str, expires_at: datetime,
                     envelope: dict[str, Any]) -> bool:
        with self._transaction() as cursor:
            cursor.execute(
                "UPDATE waitlist_entries SET status = 'OFFERED', offer_expires_at = %s "
                "WHERE waitlist_id = %s AND status = 'OFFERING' AND offer_reservation_id = %s",
                (expires_at.replace(tzinfo=None), waitlist_id, offer_id),
            )
            if cursor.rowcount != 1:
                return False
            self._outbox(cursor, "waitlist.offered", envelope["payload"]["property_id"], envelope)
            return True

    @_retry_on_conflict
    def reset_offer(self, waitlist_id: str, offer_id: str) -> None:
        with self._transaction() as cursor:
            cursor.execute(
                "UPDATE waitlist_entries SET status = 'WAITING', offer_reservation_id = NULL, "
                "offer_triggered_by_reservation_id = NULL, offer_trace_id = NULL "
                "WHERE waitlist_id = %s AND status = 'OFFERING' AND offer_reservation_id = %s",
                (waitlist_id, offer_id),
            )

    @_retry_on_conflict
    def claim_expired(self, now: datetime) -> list[dict[str, Any]]:
        with self._transaction() as cursor:
            cursor.execute(
                "SELECT * FROM waitlist_entries WHERE status = 'OFFERED' AND offer_expires_at <= %s "
                "ORDER BY offer_expires_at, waitlist_id LIMIT 100 FOR UPDATE",
                (now.astimezone(UTC).replace(tzinfo=None),),
            )
            entries = list(cursor.fetchall())
            for entry in entries:
                cursor.execute(
                    "UPDATE waitlist_entries SET status = 'RELEASING', offer_release_target = 'EXPIRED', "
                    "offer_release_reason = 'OFFER_TIMEOUT' WHERE waitlist_id = %s AND status = 'OFFERED'",
                    (entry["waitlist_id"],),
                )
            return [{**entry, "status": "RELEASING", "offer_release_target": "EXPIRED",
                     "offer_release_reason": "OFFER_TIMEOUT"} for entry in entries]

    @_retry_on_conflict
    def releasing(self) -> list[dict[str, Any]]:
        with self._transaction() as cursor:
            cursor.execute(
                "SELECT * FROM waitlist_entries WHERE status = 'RELEASING' ORDER BY offer_expires_at, waitlist_id"
            )
            return list(cursor.fetchall())

    @_retry_on_conflict
    def finish_release(self, waitlist_id: str, offer_id: str,
                       envelope: dict[str, Any] | None) -> dict[str, Any] | None:
        with self._transaction() as cursor:
            entry = self._entry(cursor, waitlist_id, lock=True)
            if entry is None or entry["status"] != "RELEASING" or entry.get("offer_reservation_id") != offer_id:
                return None
            target = entry.get("offer_release_target")
            if target not in ("LEFT", "EXPIRED"):
                raise WaitlistConflict("A releasing offer needs a terminal state")
            cursor.execute(
                "UPDATE waitlist_entries SET status = %s, offer_release_target = NULL "
                "WHERE waitlist_id = %s AND status = 'RELEASING' AND offer_reservation_id = %s",
                (target, waitlist_id, offer_id),
            )
            if cursor.rowcount != 1:
                return None
            if target == "EXPIRED" and envelope is not None:
                self._outbox(cursor, "waitlist.expired", entry["property_id"], envelope)
            return {**entry, "status": target}
