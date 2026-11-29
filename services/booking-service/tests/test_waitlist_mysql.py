"""US-10 waitlist repository against a REAL MySQL (docker compose up; host port 3307).

The unit tests in test_waitlist.py use an in-memory repository, so none of the SQL (the unique key, FOR UPDATE queue
claim, idempotent accept, the outbox writes in the same transaction) ran against MySQL. These tests do. They skip
themselves when MySQL is unreachable, and every test uses its own property id and deletes only its own rows.
"""
from __future__ import annotations

import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta

import pymysql
import pytest
from app.config import load_settings
from app.repository.waitlist import (
    MySQLWaitlistRepository,
    WaitlistAlreadyExists,
    WaitlistConflict,
    WaitlistIdempotencyConflict,
)

SETTINGS = load_settings()
CHECK_IN = date.today() + timedelta(days=90)
CHECK_OUT = CHECK_IN + timedelta(days=3)


def envelope(topic: str, property_id: str) -> dict:
    return {"event_type": topic, "payload": {"property_id": property_id}}


@pytest.fixture(scope="module")
def repo():
    r = MySQLWaitlistRepository(SETTINGS)
    try:
        connection = r.connect()
        with connection.cursor() as cursor:
            cursor.execute("SELECT offer_reservation_id FROM waitlist_entries LIMIT 1")  # needs migration V002
        connection.close()
    except pymysql.MySQLError as exc:
        pytest.skip(
            f"MySQL with the V002 waitlist migration not reachable on {SETTINGS.mysql_host}:{SETTINGS.mysql_port}: {exc}"
        )
    return r


@pytest.fixture
def prop(repo):
    property_id = "it-prop-" + uuid.uuid4().hex[:12]
    yield property_id
    connection = repo.connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM waitlist_entries WHERE property_id = %s", (property_id,))
            cursor.execute("DELETE FROM outbox_events WHERE msg_key = %s", (property_id,))
        connection.commit()
    finally:
        connection.close()


def join(repo, property_id, guest="guest-1", check_in=CHECK_IN, check_out=CHECK_OUT):
    waitlist_id = "waitlist-" + str(uuid.uuid4())
    entry = {
        "waitlist_id": waitlist_id,
        "property_id": property_id,
        "guest_id": guest,
        "check_in": check_in,
        "check_out": check_out,
        "guest_count": 2,
        "trace_id": "trace-" + uuid.uuid4().hex[:8],
    }
    return repo.join(entry, envelope("waitlist.joined", property_id))


def outbox(repo, property_id, topic):
    connection = repo.connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT envelope FROM outbox_events WHERE msg_key = %s AND topic = %s ORDER BY id",
                (property_id, topic),
            )
            values = [next(iter(row.values())) if isinstance(row, dict) else row[0] for row in cursor.fetchall()]
            return [json.loads(v) if isinstance(v, str) else v for v in values]
    finally:
        connection.close()


def offer(repo, prop_id, waitlist_id, minutes=15):
    claimed = repo.claim_next(prop_id, CHECK_IN, CHECK_OUT, "reservation-trigger", "trace-offer", set())
    assert claimed is not None and claimed["waitlist_id"] == waitlist_id
    expires = datetime.now(UTC) + timedelta(minutes=minutes)
    assert repo.mark_offered(waitlist_id, claimed["offer_reservation_id"], expires, envelope("waitlist.offered", prop_id))
    return claimed["offer_reservation_id"]


def test_join_writes_entry_and_outbox_together_and_reports_position(repo, prop):
    first = join(repo, prop, "guest-a")
    second = join(repo, prop, "guest-b")
    assert first["position"] == 1 and second["position"] == 2
    assert first["status"] == "WAITING" and first["guest_count"] == 2
    assert len(outbox(repo, prop, "waitlist.joined")) == 2


def test_duplicate_join_is_rejected_and_leaves_no_second_event(repo, prop):
    entry = {
        "waitlist_id": "waitlist-" + str(uuid.uuid4()), "property_id": prop, "guest_id": "guest-dup",
        "check_in": CHECK_IN, "check_out": CHECK_OUT, "guest_count": 1, "trace_id": "trace-x",
    }
    repo.join(entry, envelope("waitlist.joined", prop))
    again = {**entry, "waitlist_id": "waitlist-" + str(uuid.uuid4())}
    with pytest.raises(WaitlistAlreadyExists):
        repo.join(again, envelope("waitlist.joined", prop))
    assert len(outbox(repo, prop, "waitlist.joined")) == 1  # the failed join rolled its outbox row back


def test_claim_next_is_first_in_first_out_and_skips_non_overlapping_dates(repo, prop):
    later = join(repo, prop, "guest-late", CHECK_IN + timedelta(days=30), CHECK_OUT + timedelta(days=30))
    first = join(repo, prop, "guest-first")
    second = join(repo, prop, "guest-second")
    claimed = repo.claim_next(prop, CHECK_IN, CHECK_OUT, "reservation-t", "trace-t", set())
    assert claimed["waitlist_id"] == first["waitlist_id"]
    assert claimed["status"] == "OFFERING" and claimed["offer_reservation_id"].startswith("reservation-")
    claimed2 = repo.claim_next(prop, CHECK_IN, CHECK_OUT, "reservation-t", "trace-t", set())
    assert claimed2["waitlist_id"] == second["waitlist_id"]
    assert repo.claim_next(prop, CHECK_IN, CHECK_OUT, "reservation-t", "trace-t", set()) is None  # "later" does not overlap
    assert repo.get(later["waitlist_id"])["status"] == "WAITING"


def test_concurrent_claims_never_offer_the_same_waiter_twice(repo, prop):
    ids = {join(repo, prop, f"guest-{n}")["waitlist_id"] for n in range(3)}
    barrier = threading.Barrier(6)

    def claim(_):
        barrier.wait()
        return repo.claim_next(prop, CHECK_IN, CHECK_OUT, "reservation-t", "trace-t", set())

    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(claim, range(6)))
    won = [r["waitlist_id"] for r in results if r is not None]
    assert sorted(won) == sorted(ids)  # 3 waiters, 6 racing workers: each waiter claimed exactly once
    assert len(set(won)) == 3


def test_accept_is_idempotent_and_emits_one_booking_request(repo, prop):
    entry = join(repo, prop, "guest-acc")
    offer(repo, prop, entry["waitlist_id"])
    now = datetime.now(UTC)
    barrier = threading.Barrier(5)

    def accept(_):
        barrier.wait()
        return repo.accept(entry["waitlist_id"], "guest-acc", "accept-key-0001", now, envelope("booking.requested", prop))

    with ThreadPoolExecutor(5) as pool:
        results = list(pool.map(accept, range(5)))
    assert {r["status"] for r in results} == {"ACCEPTED"}
    assert len(outbox(repo, prop, "booking.requested")) == 1  # five identical retries, one booking request
    with pytest.raises(WaitlistConflict):
        repo.accept(entry["waitlist_id"], "guest-acc", "a-different-key-1", now, envelope("booking.requested", prop))


def test_same_idempotency_key_cannot_accept_two_different_offers(repo, prop):
    a = join(repo, prop, "guest-two", CHECK_IN, CHECK_OUT)
    b = join(repo, prop, "guest-two", CHECK_IN + timedelta(days=40), CHECK_OUT + timedelta(days=40))
    offer(repo, prop, a["waitlist_id"])
    repo.accept(a["waitlist_id"], "guest-two", "shared-key-0001", datetime.now(UTC), envelope("booking.requested", prop))
    claimed = repo.claim_next(prop, CHECK_IN + timedelta(days=40), CHECK_OUT + timedelta(days=40), "r", "t", set())
    repo.mark_offered(b["waitlist_id"], claimed["offer_reservation_id"], datetime.now(UTC) + timedelta(minutes=15),
                      envelope("waitlist.offered", prop))
    with pytest.raises(WaitlistIdempotencyConflict):
        repo.accept(b["waitlist_id"], "guest-two", "shared-key-0001", datetime.now(UTC), envelope("booking.requested", prop))


def test_expired_offer_moves_to_releasing_then_expired_with_one_event(repo, prop):
    entry = join(repo, prop, "guest-exp")
    offer_id = offer(repo, prop, entry["waitlist_id"], minutes=-1)  # already past its expiry
    expired = [e for e in repo.claim_expired(datetime.now(UTC)) if e["waitlist_id"] == entry["waitlist_id"]]
    assert expired and expired[0]["status"] == "RELEASING"
    assert repo.get(entry["waitlist_id"])["status"] == "RELEASING"
    done = repo.finish_release(entry["waitlist_id"], offer_id, envelope("waitlist.expired", prop))
    assert done["status"] == "EXPIRED"
    again = repo.finish_release(entry["waitlist_id"], offer_id, envelope("waitlist.expired", prop))
    assert again is None  # a second call is a no-op
    assert len(outbox(repo, prop, "waitlist.expired")) == 1


def test_leaving_an_active_offer_releases_it_before_marking_left(repo, prop):
    entry = join(repo, prop, "guest-leave")
    offer_id = offer(repo, prop, entry["waitlist_id"])
    left = repo.leave(entry["waitlist_id"], "guest-leave")
    assert left["status"] == "RELEASING"
    assert repo.finish_release(entry["waitlist_id"], offer_id, None)["status"] == "LEFT"
    assert repo.leave(entry["waitlist_id"], "guest-leave")["status"] == "LEFT"  # leaving twice is harmless
    with pytest.raises(PermissionError):
        repo.leave(entry["waitlist_id"], "someone-else")
