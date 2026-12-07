"""MySQL repository for the `api_idempotency` table in booking_db (US-19 part 1).

The PRIMARY KEY (idem_key, endpoint, actor_id) is the guard: two parallel requests with the same key cannot both insert,
exactly as `calendar_nights` guards double-booking. Verified by tests/test_integration.py against a real MySQL.
"""
from __future__ import annotations

import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import pymysql
from pymysql.cursors import DictCursor

from ..config import BOOKING_DB_NAME, Settings
from .base import IdempotencyRecord, RepositoryUnavailable

_DUPLICATE_KEY = 1062


class MySQLIdempotencyRepository:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @contextmanager
    def _cursor(self) -> Iterator[Any]:
        s = self._settings
        try:
            conn = pymysql.connect(
                host=s.mysql_host, port=s.mysql_port, user=s.mysql_user, password=s.mysql_password,
                database=BOOKING_DB_NAME, charset="utf8mb4", cursorclass=DictCursor, autocommit=True, connect_timeout=3,
                ssl_disabled=True,
            )
        except pymysql.err.OperationalError as exc:
            raise RepositoryUnavailable(str(exc)) from exc
        try:
            with conn.cursor() as cur:
                yield cur
        except pymysql.err.OperationalError as exc:
            raise RepositoryUnavailable(str(exc)) from exc
        finally:
            conn.close()

    def get(self, idem_key: str, endpoint: str, actor_id: str) -> IdempotencyRecord | None:
        with self._cursor() as cur:
            cur.execute(
                "SELECT request_hash, status_code, response_body FROM api_idempotency "
                "WHERE idem_key=%s AND endpoint=%s AND actor_id=%s",
                (idem_key, endpoint, actor_id),
            )
            row = cur.fetchone()
        if row is None:
            return None
        body = row["response_body"]
        parsed = json.loads(body) if isinstance(body, str) else body
        return IdempotencyRecord(row["request_hash"], int(row["status_code"]), parsed)

    def save(self, idem_key: str, endpoint: str, actor_id: str, record: IdempotencyRecord) -> bool:
        with self._cursor() as cur:
            try:
                cur.execute(
                    "INSERT INTO api_idempotency (idem_key, endpoint, actor_id, request_hash, status_code, response_body) "
                    "VALUES (%s,%s,%s,%s,%s,%s)",
                    (
                        idem_key, endpoint, actor_id, record.request_hash, record.status_code,
                        json.dumps(record.response_body),
                    ),
                )
            except pymysql.err.IntegrityError as exc:
                if exc.args and exc.args[0] == _DUPLICATE_KEY:
                    return False
                raise
        return True

    def update(self, idem_key: str, endpoint: str, actor_id: str, record: IdempotencyRecord) -> None:
        with self._cursor() as cur:
            cur.execute(
                "UPDATE api_idempotency SET request_hash=%s, status_code=%s, response_body=%s "
                "WHERE idem_key=%s AND endpoint=%s AND actor_id=%s",
                (record.request_hash, record.status_code, json.dumps(record.response_body), idem_key, endpoint, actor_id),
            )

    def ping(self) -> None:
        with self._cursor() as cur:
            cur.execute("SELECT 1")
