"""MySQL repository for property_db (US-11 part 3).

Every write is ONE transaction: the listing change and its outbox row commit together or not at all (ADR-004).
Updates lock the row with SELECT ... FOR UPDATE, so two concurrent edits are serialised and the row_version check
cannot be raced. Verified against MySQL 8.0 by tests/test_mysql_integration.py (evidence: docs/evidence/S2/).
"""
from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC
from typing import Any

import pymysql
from pymysql.cursors import DictCursor

from ..config import PROPERTY_DB_NAME, Settings
from ..models.property import Property
from .base import EventBuilder, OutboxEvent, RepositoryUnavailable, StaleVersion

# Columns of `properties` a request may write. Never build SQL from client keys: changes are checked against this set.
SCALAR_COLUMNS = (
    "title", "description", "property_type", "address_line", "city", "state", "country", "postal_code", "latitude",
    "longitude", "capacity", "bedrooms", "bathrooms", "nightly_price", "cleaning_fee", "instant_book", "status",
)


class MySQLPropertyRepository:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @contextmanager
    def _transaction(self) -> Iterator[pymysql.cursors.Cursor]:
        s = self._settings
        try:
            conn = pymysql.connect(
                host=s.mysql_host, port=s.mysql_port, user=s.mysql_user, password=s.mysql_password,
                database=PROPERTY_DB_NAME, charset="utf8mb4", cursorclass=DictCursor, autocommit=False, connect_timeout=3,
            )
        except pymysql.err.OperationalError as exc:
            raise RepositoryUnavailable(str(exc)) from exc
        try:
            with conn.cursor() as cur:
                yield cur
            conn.commit()
        except pymysql.err.OperationalError as exc:
            conn.rollback()
            raise RepositoryUnavailable(str(exc)) from exc
        except BaseException:
            conn.rollback()  # any failure (stale version, bad event, bug) leaves the database untouched
            raise
        finally:
            conn.close()

    # --- writes ----------------------------------------------------------------------------------------------------

    def create_property(self, prop: Property, event: OutboxEvent) -> None:
        cols = ("property_id", "host_id", *SCALAR_COLUMNS, "created_datetime")
        values = [getattr(prop, c) for c in cols[:-1]] + [prop.created_datetime.astimezone(UTC).replace(tzinfo=None)]
        with self._transaction() as cur:
            cur.execute(f"INSERT INTO properties ({', '.join(cols)}) VALUES ({', '.join(['%s'] * len(cols))})", values)
            self._replace_children(cur, prop.property_id, prop.amenities, prop.images)
            self._insert_outbox(cur, event)

    def update_property(
        self, property_id: str, changes: dict[str, Any], expected_row_version: int | None, make_event: EventBuilder,
    ) -> Property | None:
        scalars = {k: v for k, v in changes.items() if k in SCALAR_COLUMNS}
        assert set(changes) <= {*SCALAR_COLUMNS, "amenities", "images"}, changes
        with self._transaction() as cur:
            before = self._load(cur, property_id, lock=True)  # row lock held until commit
            if before is None:
                return None
            if expected_row_version is not None and expected_row_version != before.row_version:
                raise StaleVersion(before.row_version)
            after = before.model_copy(update={**changes, "row_version": before.row_version + 1})
            event = make_event(before, after)  # if this raises, the transaction rolls back
            sets = [f"{k} = %s" for k in scalars] + ["row_version = row_version + 1"]
            cur.execute(f"UPDATE properties SET {', '.join(sets)} WHERE property_id = %s",
                        (*scalars.values(), property_id))
            if "amenities" in changes or "images" in changes:
                self._replace_children(cur, property_id, changes.get("amenities"), changes.get("images"))
            self._insert_outbox(cur, event)
            return after

    # --- reads -----------------------------------------------------------------------------------------------------

    def get_property(self, property_id: str) -> Property | None:
        with self._transaction() as cur:
            return self._load(cur, property_id, lock=False)

    def ping(self) -> None:
        with self._transaction() as cur:
            cur.execute("SELECT 1")

    # --- helpers ---------------------------------------------------------------------------------------------------

    @staticmethod
    def _load(cur: Any, property_id: str, *, lock: bool) -> Property | None:
        cur.execute("SELECT * FROM properties WHERE property_id = %s" + (" FOR UPDATE" if lock else ""), (property_id,))
        row = cur.fetchone()
        if row is None or row["status"] == "DELETED":
            return None
        cur.execute("SELECT amenity FROM property_amenities WHERE property_id = %s ORDER BY amenity", (property_id,))
        amenities = [r["amenity"] for r in cur.fetchall()]
        cur.execute("SELECT url, alt_text FROM property_images WHERE property_id = %s ORDER BY position", (property_id,))
        images = [{"url": r["url"], "alt_text": r["alt_text"]} for r in cur.fetchall()]
        row.pop("updated_datetime", None)
        row["created_datetime"] = row["created_datetime"].replace(tzinfo=UTC)
        row["instant_book"] = bool(row["instant_book"])
        return Property(**row, amenities=amenities, images=images)

    @staticmethod
    def _replace_children(cur: Any, property_id: str, amenities: list[str] | None, images: list[dict] | None) -> None:
        """Amenities and images are replaced as a whole list (the API sends the full list), never merged."""
        if amenities is not None:
            cur.execute("DELETE FROM property_amenities WHERE property_id = %s", (property_id,))
            if amenities:
                cur.executemany("INSERT INTO property_amenities (property_id, amenity) VALUES (%s, %s)",
                                [(property_id, a) for a in amenities])
        if images is not None:
            cur.execute("DELETE FROM property_images WHERE property_id = %s", (property_id,))
            if images:
                cur.executemany(
                    "INSERT INTO property_images (image_id, property_id, url, alt_text, position) VALUES (%s,%s,%s,%s,%s)",
                    [(f"img-{uuid.uuid4()}", property_id, im["url"], im["alt_text"], i) for i, im in enumerate(images)],
                )

    @staticmethod
    def _insert_outbox(cur: Any, event: OutboxEvent) -> None:
        cur.execute("INSERT INTO outbox_events (topic, msg_key, envelope) VALUES (%s, %s, %s)",
                    (event.topic, event.msg_key, json.dumps(event.envelope)))
