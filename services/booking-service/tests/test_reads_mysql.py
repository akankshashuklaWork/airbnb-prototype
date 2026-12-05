"""US-20 part A integration tests: the read endpoints against a REAL MySQL (docker compose up; host port 3307).

Rows are created through the real worker path (BookingWorker -> MySQL transaction), then read back through the API. The
parity test runs the same scenario on the in-memory and the MySQL repository and requires identical answers, so the
fast unit tests can be trusted to describe what MySQL does. Skipped when MySQL is not reachable. Run from the repo root:
    .venv/bin/python -m pytest services/booking-service/tests/test_reads_mysql.py -v
"""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import jwt
import pymysql
import pytest
from app.config import BOOKING_DB_NAME, Settings, load_settings
from app.domain.worker import BookingWorker, PropertyInfo
from app.main import create_booking_app
from app.repository.base import RepositoryUnavailable
from app.repository.memory import InMemoryIdempotencyRepository
from app.repository.reservations_memory import InMemoryReservationRepository
from app.repository.reservations_mysql import MySQLReservationRepository
from event_contracts import make_envelope
from fastapi.testclient import TestClient

SETTINGS = Settings(**{**load_settings().__dict__, "jwt_secret": "reads-secret-0123456789-abcdefghijklmnop"})
GROUP = "it-reads-worker"
TODAY = datetime.now(UTC).date()


class Directory:
    def __init__(self, property_id: str, host_id: str) -> None:
        self.prop = PropertyInfo(property_id, host_id, "ACTIVE", 4, Decimal("120.00"), Decimal("25.00"))

    def get_property(self, property_id):
        return self.prop if property_id == self.prop.property_id else None

    def dates_available(self, *_):
        return True


def token(sub: str, role: str) -> dict[str, str]:
    now = int(time.time())
    return {
        "Authorization": "Bearer "
        + jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600}, SETTINGS.jwt_secret, algorithm="HS256")
    }


def sql(statement: str, args=()) -> list[dict]:
    conn = pymysql.connect(
        host=SETTINGS.mysql_host,
        port=SETTINGS.mysql_port,
        user=SETTINGS.mysql_user,
        password=SETTINGS.mysql_password,
        database=BOOKING_DB_NAME,
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
    )
    with conn.cursor() as cur:
        cur.execute(statement, args)
        rows = cur.fetchall()
    conn.close()
    return list(rows)


@pytest.fixture(scope="module")
def mysql_repo():
    repo = MySQLReservationRepository(SETTINGS)
    try:
        repo.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable on {SETTINGS.mysql_host}:{SETTINGS.mysql_port}: {exc}")
    return repo


@pytest.fixture
def ids():
    run = uuid.uuid4().hex[:10]
    yield {"run": run, "property": f"property-itr-{run}", "guest": f"guest-itr-{run}", "host": f"host-itr-{run}"}
    sql("DELETE FROM reservations WHERE property_id = %s", (f"property-itr-{run}",))
    sql("DELETE FROM outbox_events WHERE msg_key = %s", (f"property-itr-{run}",))
    sql("DELETE FROM processed_events WHERE consumer_group = %s AND idempotency_key LIKE %s", (GROUP, f"%{run}%"))


def book(repo, ids, start_offset: int, *, nights: int = 3, guests: int = 2, guest: str | None = None) -> str:
    """One request through the real worker; returns the reservation id."""
    rid = f"reservation-{uuid.uuid4()}"
    start = TODAY + timedelta(days=start_offset)
    payload = {
        "reservation_id": rid,
        "property_id": ids["property"],
        "guest_id": guest or ids["guest"],
        "check_in": start.isoformat(),
        "check_out": (start + timedelta(days=nights)).isoformat(),
        "guest_count": guests,
    }
    env = make_envelope(
        "booking.requested",
        "reservation",
        rid,
        payload,
        actor_id=guest or ids["guest"],
        idempotency_key=f"booking-request-{ids['run']}-{uuid.uuid4().hex[:8]}",
        trace_id=f"trace-{uuid.uuid4()}",
    )
    BookingWorker(repo, Directory(ids["property"], ids["host"]), GROUP).handle(env)
    return rid


def api(repo, ids) -> TestClient:
    class NoReviews:
        def reviewed_reservations(self, properties, trace_id=None):
            return set()

    app = create_booking_app(
        InMemoryIdempotencyRepository(), None, SETTINGS, repo, Directory(ids["property"], ids["host"]), reviews=NoReviews()
    )
    return TestClient(app, raise_server_exceptions=False)


def post(client, path, body, who):
    return client.post(path, json=body, headers=token(*who))


# --------------------------------------------------------------------------------------------------------------- tests
def test_get_returns_the_saved_reservation_and_its_history(mysql_repo, ids):
    rid = book(mysql_repo, ids, 30, nights=2)
    r = post(api(mysql_repo, ids), "/bookings/get", {"reservation_id": rid}, (ids["guest"], "guest"))
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["status"] == "PENDING" and data["host_id"] == ids["host"] and data["guest_count"] == 2
    assert data["price_breakdown"]["total"] == 289.0  # 2 x 120 + 25 + 24: read back from the JSON column
    assert data["check_in"] == (TODAY + timedelta(days=30)).isoformat() and data["booking_datetime"].endswith("Z")
    assert [(h["from_status"], h["to_status"], h["changed_by"]) for h in data["history"]] == [
        (None, "PENDING", "system-booking-worker")
    ]
    assert post(api(mysql_repo, ids), "/bookings/get", {"reservation_id": rid}, (ids["host"], "host")).status_code == 200
    assert (
        post(api(mysql_repo, ids), "/bookings/get", {"reservation_id": rid}, ("guest-someone-else", "guest")).status_code
        == 403
    )


def test_by_guest_orders_filters_and_pages_on_real_rows(mysql_repo, ids):
    rids = [book(mysql_repo, ids, 20 + 10 * i) for i in range(5)]  # five non-overlapping stays
    for i, rid in enumerate(rids):  # fix their booking times so the order does not depend on the clock
        sql("UPDATE reservations SET booking_datetime = %s WHERE reservation_id = %s", (datetime(2026, 11, 1, 12, i), rid))
    sql("UPDATE reservations SET status='CONFIRMED' WHERE reservation_id IN (%s, %s)", (rids[1], rids[3]))
    sql("UPDATE reservations SET status='CANCELLED', cancelled_by='guest' WHERE reservation_id = %s", (rids[4],))
    client, me = api(mysql_repo, ids), (ids["guest"], "guest")

    everything = post(client, "/bookings/byGuest", {"guest_id": ids["guest"]}, me).json()
    assert [i["reservation_id"] for i in everything["data"]] == rids[::-1]  # newest booking first
    assert everything["page"]["total"] == 5
    only_confirmed = post(client, "/bookings/byGuest", {"guest_id": ids["guest"], "status": ["CONFIRMED"]}, me).json()
    assert [i["reservation_id"] for i in only_confirmed["data"]] == [rids[3], rids[1]]
    second_page = post(client, "/bookings/byGuest", {"guest_id": ids["guest"], "page": 2, "page_size": 2}, me).json()
    assert [i["reservation_id"] for i in second_page["data"]] == [rids[2], rids[1]] and second_page["page"]["total"] == 5


def test_upcoming_and_review_prompt_use_the_stay_dates(mysql_repo, ids):
    future, past = book(mysql_repo, ids, 25), book(mysql_repo, ids, 10)
    sql(
        "UPDATE reservations SET check_in=%s, check_out=%s, status='CONFIRMED' WHERE reservation_id=%s",
        (TODAY - timedelta(days=9), TODAY - timedelta(days=6), past),
    )  # a stay that has finished
    client, me = api(mysql_repo, ids), (ids["guest"], "guest")
    upcoming = post(client, "/bookings/byGuest", {"guest_id": ids["guest"], "upcoming": True}, me).json()["data"]
    finished = post(client, "/bookings/byGuest", {"guest_id": ids["guest"], "upcoming": False}, me).json()["data"]
    assert [i["reservation_id"] for i in upcoming] == [future] and [i["reservation_id"] for i in finished] == [past]
    assert finished[0]["review_prompt"] is True and upcoming[0]["review_prompt"] is False


def test_by_host_lists_the_hosts_requests_oldest_first(mysql_repo, ids):
    a, b = book(mysql_repo, ids, 30), book(mysql_repo, ids, 40)
    host = (ids["host"], "host")
    client = api(mysql_repo, ids)
    listed = post(client, "/bookings/byHost", {"host_id": ids["host"]}, host).json()
    assert [i["reservation_id"] for i in listed["data"]] == [a, b] and listed["page"]["total"] == 2
    none = post(client, "/bookings/byHost", {"host_id": ids["host"], "status": ["CANCELLED"]}, host).json()
    assert none["data"] == [] and none["page"]["total"] == 0
    assert post(client, "/bookings/byHost", {"host_id": ids["host"]}, ("host-someone-else", "host")).status_code == 403


def test_by_property_lists_for_the_owner_inside_a_date_window(mysql_repo, ids):
    a, b, c = book(mysql_repo, ids, 30), book(mysql_repo, ids, 40), book(mysql_repo, ids, 50)  # each 3 nights
    host = (ids["host"], "host")
    client = api(mysql_repo, ids)
    assert [
        i["reservation_id"]
        for i in post(client, "/bookings/byProperty", {"property_id": ids["property"]}, host).json()["data"]
    ] == [a, b, c]
    window = {
        "property_id": ids["property"],
        "from": (TODAY + timedelta(days=33)).isoformat(),
        "to": (TODAY + timedelta(days=51)).isoformat(),
    }
    assert [i["reservation_id"] for i in post(client, "/bookings/byProperty", window, host).json()["data"]] == [
        b,
        c,
    ]  # a ends on day 33
    assert (
        post(client, "/bookings/byProperty", {"property_id": ids["property"]}, ("host-not-the-owner", "host")).status_code
        == 403
    )


def test_the_memory_and_mysql_repositories_give_identical_answers(mysql_repo, ids):
    """Same scenario on both repositories: if they ever disagree, the fast unit tests no longer describe MySQL."""

    def scenario(repo):
        mine = [book(repo, ids | {"run": ids["run"] + str(n)}, 20 + 10 * n, guests=g) for n, g in enumerate((2, 2, 9))]
        return mine

    def shape(client, who, path, body):
        data = post(client, path, body, who).json()
        rows = data["data"]
        return [
            (r["status"], r["check_in"], r["check_out"], r["price_breakdown"].get("total"), r["review_prompt"]) for r in rows
        ], data["page"]

    memory = InMemoryReservationRepository()
    scenario(memory)
    scenario(mysql_repo)  # guests=9 is rejected for capacity, so there are PENDING and REJECTED rows on both
    me, host = (ids["guest"], "guest"), (ids["host"], "host")
    for body_path, body, who in [
        ("/bookings/byGuest", {"guest_id": ids["guest"]}, me),
        ("/bookings/byGuest", {"guest_id": ids["guest"], "status": ["REJECTED"]}, me),
        ("/bookings/byGuest", {"guest_id": ids["guest"], "page": 2, "page_size": 2}, me),
        ("/bookings/byProperty", {"property_id": ids["property"]}, host),
        ("/bookings/byProperty", {"property_id": ids["property"], "status": ["PENDING"]}, host),
    ]:
        assert shape(api(mysql_repo, ids), who, body_path, body) == shape(api(memory, ids), who, body_path, body), body_path


def test_by_guest_never_shows_another_guests_reservations(mysql_repo, ids):
    mine = book(mysql_repo, ids, 30)
    theirs = book(mysql_repo, ids, 30, guest=ids["guest"] + "-other")  # same property and dates, a different guest
    client = api(mysql_repo, ids)
    got = post(client, "/bookings/byGuest", {"guest_id": ids["guest"]}, (ids["guest"], "guest")).json()
    assert [i["reservation_id"] for i in got["data"]] == [mine] and got["page"]["total"] == 1
    other = post(
        client, "/bookings/byGuest", {"guest_id": ids["guest"] + "-other"}, (ids["guest"] + "-other", "guest")
    ).json()
    assert [i["reservation_id"] for i in other["data"]] == [theirs]
