"""MySQL repository for user_db.

Verified against MySQL 8.0 by tests/test_mysql_integration.py (evidence: docs/evidence/S1/us01-mysql-*.txt).
"""
from __future__ import annotations

import json
from datetime import UTC
from typing import Any

import pymysql
from pymysql.cursors import DictCursor

from ..config import USER_DB_NAME, Settings
from ..models.guest import Guest
from ..models.host import Host
from .base import Credential, DuplicateEmail, RepositoryUnavailable

_DUPLICATE_ENTRY = 1062


def _prefix(text: str) -> str:
    """LIKE pattern for 'starts with', with the wildcard characters in the user's text escaped."""
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


class MySQLUserRepository:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _connect(self) -> pymysql.connections.Connection:
        s = self._settings
        try:
            return pymysql.connect(
                host=s.mysql_host, port=s.mysql_port, user=s.mysql_user, password=s.mysql_password,
                database=USER_DB_NAME, charset="utf8mb4", cursorclass=DictCursor, autocommit=False, connect_timeout=3,
            )
        except pymysql.err.OperationalError as exc:
            raise RepositoryUnavailable(str(exc)) from exc

    def create_guest(self, guest: Guest, password_hash: str) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO guests (guest_id, first_name, last_name, email, phone, location, profile_photo_url,"
                    " preferences, profile_created_datetime) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (
                        guest.guest_id, guest.first_name, guest.last_name, guest.email, guest.phone, guest.location,
                        guest.profile_photo_url,
                        json.dumps(guest.preferences) if guest.preferences is not None else None,
                        guest.profile_created_datetime.astimezone(UTC).replace(tzinfo=None),
                    ),
                )
                cur.execute(
                    "INSERT INTO credentials (role, user_id, email, password_hash) VALUES ('guest', %s, %s, %s)",
                    (guest.guest_id, guest.email, password_hash),
                )
            conn.commit()  # guest and credential commit together or not at all
        except pymysql.err.IntegrityError as exc:
            conn.rollback()
            if exc.args and exc.args[0] == _DUPLICATE_ENTRY:
                raise DuplicateEmail(guest.email) from exc
            raise
        except pymysql.err.OperationalError as exc:
            conn.rollback()
            raise RepositoryUnavailable(str(exc)) from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def get_guest(self, guest_id: str) -> Guest | None:
        row = self._fetch_one("SELECT * FROM guests WHERE guest_id = %s AND deleted_at IS NULL", (guest_id,))
        if row is None:
            return None
        preferences = row["preferences"]
        return Guest(
            guest_id=row["guest_id"], first_name=row["first_name"], last_name=row["last_name"], email=row["email"],
            phone=row["phone"], location=row["location"], profile_photo_url=row["profile_photo_url"],
            preferences=json.loads(preferences) if isinstance(preferences, str) else preferences,
            saved_properties_count=row["saved_properties_count"], booking_count=row["booking_count"],
            profile_created_datetime=row["profile_created_datetime"].replace(tzinfo=UTC),
        )

    def update_guest(self, guest_id: str, changes: dict[str, Any]) -> Guest | None:
        columns = {"first_name", "last_name", "phone", "location", "profile_photo_url", "preferences"}
        assert changes and set(changes) <= columns  # the model only lets these through; never build SQL from client keys
        values = [json.dumps(v) if k == "preferences" and v is not None else v for k, v in changes.items()]
        sql = "UPDATE guests SET " + ", ".join(f"{k} = %s" for k in changes) + " WHERE guest_id = %s AND deleted_at IS NULL"
        self._execute(sql, (*values, guest_id))
        return self.get_guest(guest_id)

    def soft_delete_guest(self, guest_id: str) -> bool:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "UPDATE guests SET deleted_at = CURRENT_TIMESTAMP(3), email = CONCAT('deleted+', guest_id, '@invalid')"
                    " WHERE guest_id = %s AND deleted_at IS NULL", (guest_id,),
                )
                if cur.rowcount == 0:
                    conn.rollback()
                    return False
                cur.execute("DELETE FROM credentials WHERE role = 'guest' AND user_id = %s", (guest_id,))
            conn.commit()  # profile marked deleted and login removed together
            return True
        except pymysql.err.OperationalError as exc:
            conn.rollback()
            raise RepositoryUnavailable(str(exc)) from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def search_guests(self, q: str | None, location: str | None, page: int, page_size: int) -> tuple[list[Guest], int]:
        where, params = ["deleted_at IS NULL"], []
        if q:
            like = _prefix(q)
            where.append("(first_name LIKE %s OR last_name LIKE %s OR email LIKE %s)")
            params += [like, like, like]
        if location:
            where.append("location LIKE %s")
            params.append(_prefix(location))
        clause = " AND ".join(where)
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(f"SELECT COUNT(*) AS n FROM guests WHERE {clause}", params)
                total = cur.fetchone()["n"]
                cur.execute(
                    f"SELECT guest_id FROM guests WHERE {clause}"
                    " ORDER BY last_name, first_name, guest_id LIMIT %s OFFSET %s",
                    (*params, page_size, (page - 1) * page_size),
                )
                ids = [row["guest_id"] for row in cur.fetchall()]
        except pymysql.err.OperationalError as exc:
            raise RepositoryUnavailable(str(exc)) from exc
        finally:
            conn.close()
        return [g for g in (self.get_guest(i) for i in ids) if g is not None], total

    def create_host(self, host: Host, password_hash: str) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO hosts (host_id, name, email, phone, profile_photo_url, host_since)"
                    " VALUES (%s,%s,%s,%s,%s,%s)",
                    (host.host_id, host.name, host.email, host.phone, host.profile_photo_url, host.host_since),
                )
                cur.execute(
                    "INSERT INTO credentials (role, user_id, email, password_hash) VALUES ('host', %s, %s, %s)",
                    (host.host_id, host.email, password_hash),
                )
            conn.commit()  # host and credential commit together or not at all
        except pymysql.err.IntegrityError as exc:
            conn.rollback()
            if exc.args and exc.args[0] == _DUPLICATE_ENTRY:
                raise DuplicateEmail(host.email) from exc
            raise
        except pymysql.err.OperationalError as exc:
            conn.rollback()
            raise RepositoryUnavailable(str(exc)) from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def get_host(self, host_id: str) -> Host | None:
        row = self._fetch_one("SELECT * FROM hosts WHERE host_id = %s AND deleted_at IS NULL", (host_id,))
        if row is None:
            return None
        return Host(
            host_id=row["host_id"], name=row["name"], email=row["email"], phone=row["phone"],
            profile_photo_url=row["profile_photo_url"], verification_status=row["verification_status"],
            response_rate=float(row["response_rate"]), response_time=row["response_time"],
            host_since=row["host_since"], access_level=row["access_level"],
        )

    def update_host(self, host_id: str, changes: dict[str, Any]) -> Host | None:
        columns = {"name", "phone", "profile_photo_url"}
        assert changes and set(changes) <= columns  # the model only lets these through; never build SQL from client keys
        sql = "UPDATE hosts SET " + ", ".join(f"{k} = %s" for k in changes) + " WHERE host_id = %s AND deleted_at IS NULL"
        self._execute(sql, (*changes.values(), host_id))
        return self.get_host(host_id)

    def get_credential(self, role: str, email: str) -> Credential | None:
        row = self._fetch_one("SELECT user_id, password_hash FROM credentials WHERE role = %s AND email = %s", (role, email))
        return Credential(row["user_id"], row["password_hash"]) if row else None

    def ping(self) -> None:
        self._fetch_one("SELECT 1 AS ok", ())

    def _execute(self, sql: str, params: tuple[Any, ...]) -> None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params)
            conn.commit()
        except pymysql.err.OperationalError as exc:
            conn.rollback()
            raise RepositoryUnavailable(str(exc)) from exc
        finally:
            conn.close()

    def _fetch_one(self, sql: str, params: tuple[Any, ...]) -> dict[str, Any] | None:
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                return cur.fetchone()
        except pymysql.err.OperationalError as exc:
            raise RepositoryUnavailable(str(exc)) from exc
        finally:
            conn.close()
