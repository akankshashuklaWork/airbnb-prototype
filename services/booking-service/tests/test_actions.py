"""US-20 part B unit tests: POST /bookings/approve and /bookings/decline.

An in-memory repository and a FAKE availability ledger that behaves like the real one (one row per property-night, RESERVE
idempotent per reservation). No database, Kafka or property-service. Run from the repo root:
    .venv/bin/python -m pytest services/booking-service/tests/test_actions.py -q
"""

from __future__ import annotations

import threading
import time
import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import jwt
import pytest
from app.config import Settings
from app.domain.ledger import DatesUnavailableError
from app.domain.worker import PropertyInfo
from app.main import create_booking_app
from app.repository.memory import InMemoryIdempotencyRepository
from app.repository.reservations_memory import InMemoryReservationRepository
from event_contracts import validate_envelope
from fastapi.testclient import TestClient
from platform_kit import TransientError

SETTINGS = Settings(jwt_secret="unit-test-secret-0123456789-abcdefghij")
HOST = "host-33333333-3333-4333-8333-333333333333"
OTHER_HOST = "host-44444444-4444-4444-8444-444444444444"
GUEST = "guest-11111111-1111-4111-8111-111111111111"
PROPERTY = "property-abc123"
TODAY = date.today()
STAY_IN, STAY_OUT = TODAY + timedelta(days=30), TODAY + timedelta(days=33)  # nights 30, 31, 32


class FakeDirectory:
    def __init__(self) -> None:
        self.down = False

    def get_property(self, property_id):
        if self.down:
            raise TransientError("property-service unreachable")
        if property_id != PROPERTY:
            return None
        return PropertyInfo(PROPERTY, HOST, "ACTIVE", 4, Decimal("100"), Decimal("20"), city="San Jose")

    def dates_available(self, *_):
        return True


class FakeLedger:
    """One row per (property, night). RESERVE is idempotent per reservation and refused if anyone else holds a night."""

    def __init__(self) -> None:
        self.held: dict[tuple[str, date], str] = {}
        self.down = False
        self.reserve_calls = 0
        self.release_calls: list[str] = []
        self.on_reserve = None  # a hook to simulate something happening while RESERVE is in flight
        self._lock = threading.Lock()

    @staticmethod
    def nights(check_in: date, check_out: date) -> list[date]:
        return [check_in + timedelta(days=i) for i in range((check_out - check_in).days)]

    def block(self, property_id: str, check_in: date, check_out: date) -> None:
        for night in self.nights(check_in, check_out):
            self.held[(property_id, night)] = "host-block"

    def reserve(self, property_id, reservation_id, check_in, check_out):
        with self._lock:
            self.reserve_calls += 1
            if self.down:
                raise TransientError("property-service unreachable")
            taken = [
                n
                for n in self.nights(check_in, check_out)
                if self.held.get((property_id, n), reservation_id) != reservation_id
            ]
            if taken:
                raise DatesUnavailableError([n.isoformat() for n in taken])
            for night in self.nights(check_in, check_out):
                self.held[(property_id, night)] = reservation_id
        if self.on_reserve:
            self.on_reserve(reservation_id)

    def release(self, property_id, reservation_id):
        with self._lock:
            if self.down:
                raise TransientError("property-service unreachable")
            self.release_calls.append(reservation_id)
            self.held = {k: v for k, v in self.held.items() if v != reservation_id}

    def holder_of(self, night: date) -> str | None:
        return self.held.get((PROPERTY, night))


def token(sub: str, role: str) -> dict[str, str]:
    now = int(time.time())
    return {
        "Authorization": "Bearer "
        + jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600}, SETTINGS.jwt_secret, algorithm="HS256")
    }


def add(repo, n: int, **over) -> str:
    rid = over.pop("reservation_id", f"reservation-{n:04d}")
    row = {
        "reservation_id": rid,
        "property_id": PROPERTY,
        "guest_id": f"guest-{n:04d}",
        "host_id": HOST,
        "check_in": STAY_IN,
        "check_out": STAY_OUT,
        "guest_count": 2,
        "price_breakdown": {
            "nights": 3,
            "nightly_price": 100.0,
            "subtotal": 300.0,
            "cleaning_fee": 20.0,
            "service_fee": 30.0,
            "total": 350.0,
            "currency": "USD",
        },
        "booking_datetime": datetime(2026, 11, 1, 12, 0, n).replace(tzinfo=None),
        "status": "PENDING",
        "cancelled_by": None,
        "cancellation_reason": None,
        "guest_message": None,
        "ai_task_id": None,
        "row_version": 1,
        "trace_id": f"trace-reservation-{n:04d}",
    } | over
    repo.rows[rid] = row
    repo.history_rows[rid] = [
        {
            "from_status": None,
            "to_status": row["status"],
            "changed_by": "system-booking-worker",
            "reason": None,
            "changed_at": row["booking_datetime"],
        }
    ]
    return rid


@pytest.fixture
def repo():
    return InMemoryReservationRepository()


@pytest.fixture
def ledger():
    return FakeLedger()


@pytest.fixture
def directory():
    return FakeDirectory()


@pytest.fixture
def client(repo, ledger, directory):
    app = create_booking_app(InMemoryIdempotencyRepository(), None, SETTINGS, repo, directory, ledger)
    return TestClient(app, raise_server_exceptions=False)


def act(client, action, body, who=(HOST, "host"), key="auto"):
    headers = token(*who) if who else {}
    if key == "auto":
        key = f"it-{uuid.uuid4()}"
    if key:
        headers["Idempotency-Key"] = key
    return client.post(f"/bookings/{action}", json=body, headers=headers)


def events(repo, topic):
    return [e for t, _, e in repo.outbox if t == topic]


# ------------------------------------------------------------------------------------------------------ approve
def test_approve_confirms_holds_the_nights_and_publishes_booking_approved(client, repo, ledger):
    rid = add(repo, 1)
    r = act(client, "approve", {"reservation_id": rid})
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["status"] == "CONFIRMED" and data["row_version"] == 2
    assert [(h["from_status"], h["to_status"], h["changed_by"]) for h in data["history"]] == [
        (None, "PENDING", "system-booking-worker"),
        ("PENDING", "CONFIRMED", HOST),
    ]
    assert all(ledger.holder_of(n) == rid for n in FakeLedger.nights(STAY_IN, STAY_OUT))  # RESERVE happened
    (event,) = events(repo, "booking.approved")
    validate_envelope(event, "booking.approved")
    assert event["trace_id"] == "trace-reservation-0001"  # the booking's own trace, from request to approval
    assert (event["payload"]["total"], event["payload"]["nights"], event["payload"]["city"]) == (350.0, 3, "San Jose")
    assert event["payload"]["approved_by"] == HOST and event["payload"]["instant_book"] is False


def test_approving_auto_declines_overlapping_pending_requests_only(client, repo):
    winner = add(repo, 1)
    overlap_a = add(repo, 2)  # the same nights, another guest
    overlap_b = add(
        repo, 3, check_in=STAY_IN + timedelta(days=2), check_out=STAY_OUT + timedelta(days=2)
    )  # shares one night
    apart = add(repo, 4, check_in=STAY_OUT, check_out=STAY_OUT + timedelta(days=2))  # starts the day the winner leaves
    elsewhere = add(repo, 5, property_id="property-other")
    assert act(client, "approve", {"reservation_id": winner}).status_code == 200
    status = {rid: repo.rows[rid]["status"] for rid in (winner, overlap_a, overlap_b, apart, elsewhere)}
    assert status == {
        winner: "CONFIRMED",
        overlap_a: "DECLINED",
        overlap_b: "DECLINED",
        apart: "PENDING",
        elsewhere: "PENDING",
    }
    declined = events(repo, "booking.declined")
    assert sorted(e["payload"]["reservation_id"] for e in declined) == sorted([overlap_a, overlap_b])
    assert {e["payload"]["reason_code"] for e in declined} == {"DATES_NO_LONGER_AVAILABLE"}
    for e in declined:
        validate_envelope(e, "booking.declined")
    assert [h["changed_by"] for h in repo.history_rows[overlap_a]] == ["system-booking-worker", "system-auto-decline"]


def test_if_the_nights_were_just_taken_the_request_is_declined_and_the_host_gets_409(client, repo, ledger):
    rid = add(repo, 1)
    ledger.block(PROPERTY, STAY_IN + timedelta(days=1), STAY_IN + timedelta(days=2))  # night 31 is blocked
    r = act(client, "approve", {"reservation_id": rid})
    assert r.status_code == 409 and r.json()["error"]["code"] == "DATES_UNAVAILABLE"
    assert r.json()["error"]["details"]["conflicting_nights"] == [(STAY_IN + timedelta(days=1)).isoformat()]
    assert repo.rows[rid]["status"] == "DECLINED"
    assert events(repo, "booking.approved") == [] and len(events(repo, "booking.declined")) == 1
    assert events(repo, "booking.declined")[0]["payload"]["reason_code"] == "DATES_NO_LONGER_AVAILABLE"


def test_property_service_down_is_503_and_nothing_changes(client, repo, ledger):
    rid = add(repo, 1)
    ledger.down = True
    r = act(client, "approve", {"reservation_id": rid})
    assert r.status_code == 503 and r.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
    assert repo.rows[rid]["status"] == "PENDING" and repo.rows[rid]["row_version"] == 1 and not repo.outbox
    ledger.down = False
    assert act(client, "approve", {"reservation_id": rid}).status_code == 200  # the host simply tries again


def test_the_property_lookup_failing_is_also_503(client, repo, directory):
    rid = add(repo, 1)
    directory.down = True
    assert act(client, "approve", {"reservation_id": rid}).status_code == 503 and repo.rows[rid]["status"] == "PENDING"


@pytest.mark.parametrize(
    "who,status,code",
    [
        ((OTHER_HOST, "host"), 403, "NOT_OWNER"),
        ((GUEST, "guest"), 403, "FORBIDDEN"),
        (None, 401, None),
    ],
)
def test_only_the_owning_host_may_approve(client, repo, who, status, code):
    rid = add(repo, 1)
    r = act(client, "approve", {"reservation_id": rid}, who)
    assert r.status_code == status and (code is None or r.json()["error"]["code"] == code)
    assert repo.rows[rid]["status"] == "PENDING"


def test_unknown_reservation_is_404(client):
    r = act(client, "approve", {"reservation_id": "reservation-nope"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "RESERVATION_NOT_FOUND"


@pytest.mark.parametrize("status", ["CONFIRMED", "DECLINED", "REJECTED", "CANCELLED", "EXPIRED"])
def test_only_a_pending_reservation_can_be_approved(client, repo, ledger, status):
    rid = add(repo, 1, status=status)
    r = act(client, "approve", {"reservation_id": rid})
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"
    assert r.json()["error"]["details"]["current_status"] == status and ledger.reserve_calls == 0


def test_a_stale_row_version_is_refused_and_the_current_one_works(client, repo, ledger):
    rid = add(repo, 1, row_version=3)
    r = act(client, "approve", {"reservation_id": rid, "expected_row_version": 2})
    assert r.status_code == 409 and r.json()["error"]["code"] == "STALE_VERSION"
    assert r.json()["error"]["details"]["current_version"] == 3 and ledger.reserve_calls == 0
    assert act(client, "approve", {"reservation_id": rid, "expected_row_version": 3}).status_code == 200


# ------------------------------------------------------------------------------------------------------ idempotency
def test_the_same_key_replays_the_answer_without_asking_the_ledger_again(client, repo, ledger):
    rid = add(repo, 1)
    key = f"it-{uuid.uuid4()}"
    first, second = (
        act(client, "approve", {"reservation_id": rid}, key=key),
        act(client, "approve", {"reservation_id": rid}, key=key),
    )
    assert first.status_code == second.status_code == 200 and first.json()["data"] == second.json()["data"]
    assert ledger.reserve_calls == 1 and len(events(repo, "booking.approved")) == 1


def test_the_same_key_for_a_different_request_is_409(client, repo):
    a, b = add(repo, 1), add(repo, 2, check_in=STAY_IN + timedelta(days=20), check_out=STAY_OUT + timedelta(days=20))
    key = f"it-{uuid.uuid4()}"
    act(client, "approve", {"reservation_id": a}, key=key)
    r = act(client, "approve", {"reservation_id": b}, key=key)
    assert (
        r.status_code == 409
        and r.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
        and repo.rows[b]["status"] == "PENDING"
    )


@pytest.mark.parametrize("key", [None, "short", "has spaces in it!"])
def test_a_missing_or_malformed_idempotency_key_is_422(client, repo, key):
    rid = add(repo, 1)
    r = act(client, "approve", {"reservation_id": rid}, key=key)
    assert r.status_code == 422 and repo.rows[rid]["status"] == "PENDING"


# ------------------------------------------------------------------------------------------------ the saga's safety nets
def test_a_second_approval_with_a_new_key_is_refused_and_keeps_the_nights(client, repo, ledger):
    rid = add(repo, 1)
    act(client, "approve", {"reservation_id": rid})
    r = act(client, "approve", {"reservation_id": rid})  # a fresh key, so not a replay
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"
    assert ledger.release_calls == [] and all(ledger.holder_of(n) == rid for n in FakeLedger.nights(STAY_IN, STAY_OUT))


def test_a_commit_failure_keeps_the_hold_so_the_retry_simply_continues(client, repo, ledger):
    rid = add(repo, 1)
    original = repo.transaction

    def failing_transaction():
        ctx = original()

        class Boom:
            def __enter__(self_inner):
                tx = ctx.__enter__()
                real_add = tx.add_event

                def boom(topic, key, envelope):
                    real_add(topic, key, envelope)
                    raise RuntimeError("database failed while writing the event")

                tx.add_event = boom
                return tx

            def __exit__(self_inner, *exc):
                return ctx.__exit__(*exc)

        return Boom()

    repo.transaction = failing_transaction
    r = act(client, "approve", {"reservation_id": rid})
    assert r.status_code == 500
    assert repo.rows[rid]["status"] == "PENDING" and not repo.outbox  # rolled back
    # The hold is KEPT. The real property-service never lets a released reservation_id reserve again, so releasing here
    # would make every retry fail; RESERVE is idempotent per reservation, so the retry just goes on.
    assert ledger.release_calls == [] and set(ledger.held.values()) == {rid}
    repo.transaction = original  # the database is back
    retry = act(client, "approve", {"reservation_id": rid})
    assert retry.status_code == 200 and repo.rows[rid]["status"] == "CONFIRMED" and ledger.reserve_calls == 2


def test_if_only_the_version_moved_meanwhile_it_is_a_stale_409_and_the_hold_is_kept(client, repo, ledger):
    rid = add(repo, 1)

    def bump_version(reservation_id):  # something edited the row while RESERVE was in flight; it is still PENDING
        repo.rows[reservation_id]["row_version"] = 7

    ledger.on_reserve = bump_version
    r = act(client, "approve", {"reservation_id": rid, "expected_row_version": 1})
    assert r.status_code == 409 and r.json()["error"]["code"] == "STALE_VERSION"
    assert r.json()["error"]["details"]["current_version"] == 7
    assert ledger.release_calls == [] and set(ledger.held.values()) == {rid}  # a PENDING reservation keeps its hold


def test_if_an_earlier_copy_confirmed_it_in_the_meantime_the_nights_are_not_released(client, repo, ledger):
    rid = add(repo, 1)

    def confirm_elsewhere(reservation_id):  # another copy of this approval commits while ours is in flight
        with repo.transaction() as tx:
            tx.set_status(reservation_id, "CONFIRMED", changed_by=HOST, reason=None, trace_id="t")

    ledger.on_reserve = confirm_elsewhere
    r = act(client, "approve", {"reservation_id": rid})
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"
    assert ledger.release_calls == [] and ledger.holder_of(STAY_IN) == rid  # a confirmed stay keeps its nights


def test_if_the_host_declined_it_in_the_meantime_the_nights_are_released(client, repo, ledger):
    rid = add(repo, 1)

    def decline_elsewhere(reservation_id):
        with repo.transaction() as tx:
            tx.set_status(reservation_id, "DECLINED", changed_by=HOST, reason="HOST_DECLINED", trace_id="t")

    ledger.on_reserve = decline_elsewhere
    assert act(client, "approve", {"reservation_id": rid}).status_code == 409
    assert ledger.release_calls == [rid] and ledger.held == {}


def test_ten_hosts_approving_overlapping_requests_at_once_confirm_exactly_one(client, repo, ledger):
    rids = [add(repo, n, guest_id=f"guest-{n:04d}") for n in range(10)]  # ten guests, the same nights
    barrier = threading.Barrier(10)
    answers: list[int] = []

    def approve(rid):
        barrier.wait()
        answers.append(act(client, "approve", {"reservation_id": rid}).status_code)

    threads = [threading.Thread(target=approve, args=(rid,)) for rid in rids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    statuses = [repo.rows[r]["status"] for r in rids]
    assert sorted(answers) == [200] + [409] * 9
    assert statuses.count("CONFIRMED") == 1 and statuses.count("DECLINED") == 9
    winner = rids[statuses.index("CONFIRMED")]
    assert {ledger.holder_of(n) for n in FakeLedger.nights(STAY_IN, STAY_OUT)} == {winner}
    assert len(events(repo, "booking.approved")) == 1 and len(events(repo, "booking.declined")) == 9  # no duplicates


# ------------------------------------------------------------------------------------------------------ decline
def test_decline_marks_it_declined_with_the_reason_and_publishes(client, repo, ledger):
    rid = add(repo, 1)
    r = act(client, "decline", {"reservation_id": rid, "reason": "Maintenance that week"})
    assert r.status_code == 200 and r.json()["data"]["status"] == "DECLINED" and r.json()["data"]["row_version"] == 2
    assert [(h["to_status"], h["changed_by"], h["reason"]) for h in r.json()["data"]["history"]][-1] == (
        "DECLINED",
        HOST,
        "Maintenance that week",
    )
    (event,) = events(repo, "booking.declined")
    validate_envelope(event, "booking.declined")
    assert event["payload"]["reason_code"] == "HOST_DECLINED" and event["payload"]["reason"] == "Maintenance that week"
    assert ledger.reserve_calls == 0  # declining never touches the calendar


def test_decline_without_a_reason_still_works(client, repo):
    rid = add(repo, 1)
    r = act(client, "decline", {"reservation_id": rid})
    assert r.status_code == 200
    assert "reason" not in events(repo, "booking.declined")[0]["payload"]


@pytest.mark.parametrize("who,status", [((OTHER_HOST, "host"), 403), ((GUEST, "guest"), 403), (None, 401)])
def test_only_the_owning_host_may_decline(client, repo, who, status):
    rid = add(repo, 1)
    assert (
        act(client, "decline", {"reservation_id": rid}, who).status_code == status and repo.rows[rid]["status"] == "PENDING"
    )


@pytest.mark.parametrize("status", ["CONFIRMED", "DECLINED", "CANCELLED"])
def test_only_a_pending_reservation_can_be_declined(client, repo, status):
    rid = add(repo, 1, status=status)
    r = act(client, "decline", {"reservation_id": rid})
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_STATE_TRANSITION"


def test_decline_is_idempotent_on_its_key(client, repo):
    rid = add(repo, 1)
    key = f"it-{uuid.uuid4()}"
    a, b = (act(client, "decline", {"reservation_id": rid, "reason": "No"}, key=key) for _ in range(2))
    assert a.status_code == b.status_code == 200 and len(events(repo, "booking.declined")) == 1
    assert act(client, "decline", {"reservation_id": rid, "reason": "Different"}, key=key).status_code == 409


def test_the_approve_and_decline_routes_are_in_the_api_spec(client):
    from api_contract.conformance import compare_routes, load_endpoints

    missing, extra = compare_routes(client.app, load_endpoints("booking-service"))
    assert extra == [] and not {("POST", "/bookings/approve"), ("POST", "/bookings/decline")} & set(missing)


def test_the_status_history_stays_ordered_after_a_decline(client, repo):
    rid = add(repo, 1)
    act(client, "decline", {"reservation_id": rid})
    assert [h["to_status"] for h in repo.history_rows[rid]] == ["PENDING", "DECLINED"]
    assert repo.history_rows[rid][-1]["changed_at"].replace(tzinfo=UTC) >= repo.history_rows[rid][0]["changed_at"].replace(
        tzinfo=UTC
    )
