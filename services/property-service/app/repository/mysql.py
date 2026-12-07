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
from datetime import UTC, date, timedelta
from typing import Any

import pymysql
from pymysql.cursors import DictCursor

from ..config import PROPERTY_DB_NAME, Settings
from ..models.property import Property
from ..models.search import SearchCriteria
from .base import (
    MAX_CITIES,
    AvailabilityEventBuilder,
    AvailabilityView,
    BlockNotFound,
    DatesUnavailable,
    EventBuilder,
    Facets,
    NotAHostBlock,
    OutboxEvent,
    RepositoryUnavailable,
    ReservationMismatch,
    SavedEventBuilder,
    StaleAvailability,
    StaleVersion,
)

# Columns of `properties` a request may write. Never build SQL from client keys: changes are checked against this set.
SCALAR_COLUMNS = (
    "title", "description", "property_type", "address_line", "city", "state", "country", "postal_code", "latitude",
    "longitude", "capacity", "bedrooms", "bathrooms", "nightly_price", "cleaning_fee", "instant_book", "status",
)


# The same three indexes tests/performance/index_impact.py ignores; the table itself is never changed.
NO_INDEX_HINT = "IGNORE INDEX (idx_prop_search, idx_prop_rating, idx_prop_host)"


class MySQLPropertyRepository:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        # Reported in meta.strategy so a benchmark can prove which plan family served it (BYPASS responses only).
        self.search_strategy = "mysql_no_index" if settings.search_ignore_indexes else "mysql_indexed"

    def search_from(self) -> str:
        return "properties p " + NO_INDEX_HINT if self._settings.search_ignore_indexes else "properties p"

    @contextmanager
    def _transaction(self) -> Iterator[pymysql.cursors.Cursor]:
        s = self._settings
        try:
            conn = pymysql.connect(
                host=s.mysql_host, port=s.mysql_port, user=s.mysql_user, password=s.mysql_password,
                database=PROPERTY_DB_NAME, charset="utf8mb4", cursorclass=DictCursor, autocommit=False, connect_timeout=3,
                ssl_disabled=True,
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

    # --- availability ledger (US-13; docs/database-design.md "Reserve operation") -------------------------------
    #
    # Every write first locks the property row (SELECT ... FOR UPDATE). Writers for ONE property therefore take turns,
    # which makes the version check exact and avoids deadlocks between overlapping inserts. Writers for different
    # properties never wait for each other. calendar_nights PRIMARY KEY (property_id, night) is still the final
    # guarantee: even code that skipped the lock could not store the same night twice.

    def query_availability(self, property_id: str, start: date, end: date) -> AvailabilityView | None:
        with self._transaction() as cur:
            cur.execute("SELECT availability_version, status FROM properties WHERE property_id = %s", (property_id,))
            row = cur.fetchone()
            if row is None or row["status"] == "DELETED":
                return None
            cur.execute("SELECT availability_id, start_date, end_date, source FROM availability_blocks"
                        " WHERE property_id = %s AND status = 'ACTIVE' AND start_date < %s AND end_date > %s"
                        " ORDER BY start_date, availability_id", (property_id, end, start))
            blocks = [{**b, "start_date": b["start_date"].isoformat(), "end_date": b["end_date"].isoformat()}
                      for b in cur.fetchall()]
            return AvailabilityView(row["availability_version"], blocks, self._taken(cur, property_id, start, end))

    def add_block(self, property_id: str, start: date, end: date, *, source: str, reservation_id: str | None,
                  expected_version: int | None, make_event: AvailabilityEventBuilder) -> tuple[str, int, bool] | None:
        with self._transaction() as cur:
            version = self._lock_calendar(cur, property_id, expected_version)
            if version is None:
                return None
            if reservation_id is not None:  # RESERVE is idempotent per reservation_id
                cur.execute("SELECT availability_id, property_id, start_date, end_date, status FROM availability_blocks"
                            " WHERE reservation_id = %s", (reservation_id,))
                held = cur.fetchone()
                if held is not None:
                    same = (held["property_id"], held["start_date"], held["end_date"], held["status"]) == (
                        property_id, start, end, "ACTIVE")
                    if not same:
                        raise ReservationMismatch(reservation_id)
                    return held["availability_id"], version, True  # a retry: nothing new written, no event
            taken = self._taken(cur, property_id, start, end)
            if taken:
                raise DatesUnavailable(taken)
            availability_id = f"avail-{uuid.uuid4()}"
            nights = [start + timedelta(days=i) for i in range((end - start).days)]
            try:
                cur.execute("INSERT INTO availability_blocks (availability_id, property_id, start_date, end_date, source,"
                            " reservation_id) VALUES (%s, %s, %s, %s, %s, %s)",
                            (availability_id, property_id, start, end, source, reservation_id))
                cur.executemany("INSERT INTO calendar_nights (property_id, night, availability_id) VALUES (%s, %s, %s)",
                                [(property_id, n, availability_id) for n in nights])
            except pymysql.err.IntegrityError as exc:  # the primary key caught what the check above did not
                if exc.args and exc.args[0] == 1062 and "uq_block_reservation" in str(exc):
                    raise ReservationMismatch(reservation_id) from exc  # same reservation_id held on another property
                if exc.args and exc.args[0] == 1062:
                    raise DatesUnavailable(self._taken(cur, property_id, start, end) or nights) from exc
                raise
            version = self._bump(cur, property_id, version)
            self._insert_outbox(cur, make_event(version, start, end, reservation_id, source))
            return availability_id, version, False

    def remove_block(self, property_id: str, *, availability_id: str | None, reservation_id: str | None,
                     make_event: AvailabilityEventBuilder) -> int | None:
        with self._transaction() as cur:
            version = self._lock_calendar(cur, property_id, None)
            if version is None:
                return None
            column, value = ("availability_id", availability_id) if availability_id else ("reservation_id", reservation_id)
            cur.execute(f"SELECT availability_id, start_date, end_date, status, source, reservation_id"
                        f" FROM availability_blocks WHERE property_id = %s AND {column} = %s", (property_id, value))
            block = cur.fetchone()
            if block is None:
                raise BlockNotFound(value)
            if availability_id and block["source"] != "HOST":
                raise NotAHostBlock(availability_id)
            if block["status"] == "RELEASED":
                return version  # already freed: idempotent, no event
            cur.execute("UPDATE availability_blocks SET status = 'RELEASED' WHERE availability_id = %s",
                        (block["availability_id"],))
            cur.execute("DELETE FROM calendar_nights WHERE availability_id = %s", (block["availability_id"],))
            version = self._bump(cur, property_id, version)
            self._insert_outbox(cur, make_event(version, block["start_date"], block["end_date"],
                                                block["reservation_id"], block["source"]))
            return version

    @staticmethod
    def _lock_calendar(cur: Any, property_id: str, expected_version: int | None) -> int | None:
        cur.execute("SELECT availability_version, status FROM properties WHERE property_id = %s FOR UPDATE",
                    (property_id,))
        row = cur.fetchone()
        if row is None or row["status"] == "DELETED":
            return None
        if expected_version is not None and expected_version != row["availability_version"]:
            raise StaleAvailability(row["availability_version"])
        return row["availability_version"]

    @staticmethod
    def _taken(cur: Any, property_id: str, start: date, end: date) -> list[date]:
        cur.execute("SELECT night FROM calendar_nights WHERE property_id = %s AND night >= %s AND night < %s"
                    " ORDER BY night", (property_id, start, end))
        return [r["night"] for r in cur.fetchall()]

    @staticmethod
    def _bump(cur: Any, property_id: str, version: int) -> int:
        cur.execute("UPDATE properties SET availability_version = availability_version + 1 WHERE property_id = %s",
                    (property_id,))
        return version + 1

    # --- saved properties (US-06) --------------------------------------------------------------------------------

    def set_saved(self, guest_id: str, property_id: str, save: bool, make_event: SavedEventBuilder) -> bool | None:
        with self._transaction() as cur:
            # The property row lock makes two clicks on the same listing take turns, so the change count n below can
            # never be handed out twice (two events with one idempotency key would make the consumer drop one).
            cur.execute("SELECT status FROM properties WHERE property_id = %s FOR UPDATE", (property_id,))
            row = cur.fetchone()
            if row is None or row["status"] == "DELETED":
                return None
            pair = (guest_id, property_id)
            if save:
                cur.execute("INSERT IGNORE INTO saved_properties (guest_id, property_id) VALUES (%s, %s)", pair)
            else:
                cur.execute("DELETE FROM saved_properties WHERE guest_id = %s AND property_id = %s", pair)
            if cur.rowcount == 1:  # the state really changed: announce it, once
                cur.execute(
                    "SELECT COUNT(*) AS n FROM outbox_events WHERE topic = 'property.saved' AND msg_key = %s"
                    " AND JSON_UNQUOTE(JSON_EXTRACT(envelope, '$.payload.guest_id')) = %s", (property_id, guest_id),
                )
                self._insert_outbox(cur, make_event(cur.fetchone()["n"] + 1))
            return save

    def list_saved(self, guest_id: str, offset: int, limit: int) -> tuple[list[Property], int]:
        where = ("FROM saved_properties s JOIN properties p USING (property_id)"
                 " WHERE s.guest_id = %s AND p.status <> 'DELETED'")
        with self._transaction() as cur:
            cur.execute(f"SELECT COUNT(*) AS total {where}", (guest_id,))
            total = cur.fetchone()["total"]
            cur.execute(f"SELECT s.property_id {where} ORDER BY s.saved_at DESC, s.property_id LIMIT %s OFFSET %s",
                        (guest_id, limit, offset))
            return self._load_page(cur, [r["property_id"] for r in cur.fetchall()]), total

    def saved_among(self, guest_id: str, property_ids: list[str]) -> set[str]:
        if not property_ids:
            return set()
        with self._transaction() as cur:
            cur.execute(f"SELECT property_id FROM saved_properties WHERE guest_id = %s AND property_id IN"
                        f" ({', '.join(['%s'] * len(property_ids))})", (guest_id, *property_ids))
            return {r["property_id"] for r in cur.fetchall()}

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
            where.append(f"p.property_id IN (SELECT a.property_id FROM property_amenities a"
                         f" WHERE a.amenity IN ({', '.join(['%s'] * len(c.amenities))})"
                         f" GROUP BY a.property_id HAVING COUNT(*) = %s)")
            params += [*c.amenities, len(c.amenities)]
        if c.check_in is not None:  # no booked or blocked night in [check_in, check_out)
            where.append("NOT EXISTS (SELECT 1 FROM calendar_nights n WHERE n.property_id = p.property_id"
                         " AND n.night >= %s AND n.night < %s)")
            params += [c.check_in, c.check_out]
        clause = " AND ".join(where)
        with self._transaction() as cur:
            cur.execute(f"SELECT COUNT(*) AS total FROM {self.search_from()} WHERE {clause}", params)
            total = cur.fetchone()["total"]
            cur.execute(f"SELECT p.property_id FROM {self.search_from()} WHERE {clause} ORDER BY {_ORDER_BY[c.sort]}"
                        " LIMIT %s OFFSET %s", [*params, c.limit, c.offset])
            ids = [r["property_id"] for r in cur.fetchall()]
            return self._load_page(cur, ids), total

    def facets(self, city_prefix: str | None) -> Facets:
        """Counts over ACTIVE listings. The typed text is a bound LIKE prefix with its wildcards escaped."""
        where, params = "status = 'ACTIVE'", []
        if city_prefix is not None:
            escaped = city_prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            where += " AND city LIKE %s"
            params.append(escaped + "%")
        with self._transaction() as cur:
            cur.execute(f"SELECT city, state, COUNT(*) AS n FROM properties WHERE {where}"
                        " GROUP BY city, state ORDER BY n DESC, city, state LIMIT %s", [*params, MAX_CITIES])
            cities = [(r["city"], r["state"], r["n"]) for r in cur.fetchall()]
            cur.execute(f"SELECT property_type, COUNT(*) AS n FROM properties WHERE {where}"
                        " GROUP BY property_type ORDER BY n DESC, property_type", params)
            types = [(r["property_type"], r["n"]) for r in cur.fetchall()]
            cur.execute(f"SELECT MIN(nightly_price) AS lo, MAX(nightly_price) AS hi, MAX(capacity) AS cap"
                        f" FROM properties WHERE {where}", params)
            row = cur.fetchone()
            return Facets(cities, types, (row["lo"], row["hi"]) if row["lo"] is not None else None, row["cap"])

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
