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
from ..models.search import SearchCriteria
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

    def search(self, c: SearchCriteria) -> tuple[list[Property], int]:
        """The search query from docs/database-design.md 3, served by idx_prop_search and calendar_nights' primary key.

        Only fixed SQL fragments are concatenated; every value the client sent travels as a bound parameter.
        """
        where = [f"p.status IN ({', '.join(['%s'] * len(c.statuses))})"]
        params: list[Any] = list(c.statuses)
        for sql_part, value in (
            ("p.city = %s", c.city), ("p.nightly_price >= %s", c.min_price), ("p.nightly_price <= %s", c.max_price),
            ("p.property_type = %s", c.property_type), ("p.capacity >= %s", c.guests),
            ("p.rating >= %s", c.min_rating), ("p.host_id = %s", c.host_id),
        ):
            if value is not None:
                where.append(sql_part)
                params.append(value)
        if c.amenities:  # the listing must have ALL requested amenities
            where.append(f"(SELECT COUNT(*) FROM property_amenities a WHERE a.property_id = p.property_id"
                         f" AND a.amenity IN ({', '.join(['%s'] * len(c.amenities))})) = %s")
            params += [*c.amenities, len(c.amenities)]
        if c.check_in is not None:  # no booked or blocked night in [check_in, check_out)
            where.append("NOT EXISTS (SELECT 1 FROM calendar_nights n WHERE n.property_id = p.property_id"
                         " AND n.night >= %s AND n.night < %s)")
            params += [c.check_in, c.check_out]
        clause = " AND ".join(where)
        with self._transaction() as cur:
            cur.execute(f"SELECT COUNT(*) AS total FROM properties p WHERE {clause}", params)
            total = cur.fetchone()["total"]
            cur.execute(f"SELECT p.property_id FROM properties p WHERE {clause} ORDER BY {_ORDER_BY[c.sort]}"
                        " LIMIT %s OFFSET %s", [*params, c.limit, c.offset])
            ids = [r["property_id"] for r in cur.fetchall()]
            return self._load_page(cur, ids), total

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
    def _load_page(cur: Any, ids: list[str]) -> list[Property]:
        """Three queries for a whole page (rows, amenities, images) instead of three per listing."""
        if not ids:
            return []
        marks = ", ".join(["%s"] * len(ids))
        cur.execute(f"SELECT * FROM properties WHERE property_id IN ({marks})", ids)
        rows = {r["property_id"]: r for r in cur.fetchall()}
        amenities: dict[str, list[str]] = {pid: [] for pid in ids}
        cur.execute(f"SELECT property_id, amenity FROM property_amenities WHERE property_id IN ({marks})"
                    " ORDER BY amenity", ids)
        for r in cur.fetchall():
            amenities[r["property_id"]].append(r["amenity"])
        images: dict[str, list[dict[str, str]]] = {pid: [] for pid in ids}
        cur.execute(f"SELECT property_id, url, alt_text FROM property_images WHERE property_id IN ({marks})"
                    " ORDER BY position", ids)
        for r in cur.fetchall():
            images[r["property_id"]].append({"url": r["url"], "alt_text": r["alt_text"]})
        page = []
        for pid in ids:  # keep the ORDER BY order
            row = rows[pid]
            row.pop("updated_datetime", None)
            row["created_datetime"] = row["created_datetime"].replace(tzinfo=UTC)
            row["instant_book"] = bool(row["instant_book"])
            page.append(Property(**row, amenities=amenities[pid], images=images[pid]))
        return page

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


# property_id last, so rows that tie come back in the same order on every page (stable paging).
_ORDER_BY = {
    "rating_desc": "p.rating DESC, p.nightly_price ASC, p.property_id ASC",
    "price_asc": "p.nightly_price ASC, p.rating DESC, p.property_id ASC",
    "price_desc": "p.nightly_price DESC, p.rating DESC, p.property_id ASC",
}
