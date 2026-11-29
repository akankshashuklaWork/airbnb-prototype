from __future__ import annotations

import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace
from typing import Any

import jwt
import pytest
from api_contract import ApiError, create_app
from app.api.waitlist import router
from app.config import Settings
from app.domain.ledger import DatesUnavailableError
from app.domain.security import Claims
from app.domain.waitlist import WaitlistService
from app.domain.waitlist_worker import WaitlistWorker
from app.models.waitlist import WaitlistJoinRequest
from app.repository.waitlist import (
    WaitlistAlreadyExists,
    WaitlistConflict,
    WaitlistIdempotencyConflict,
    WaitlistNotFound,
)
from event_contracts import validate_envelope
from fastapi.testclient import TestClient


class MemoryWaitlistRepository:
    def __init__(self):
        self.entries: dict[str, dict[str, Any]] = {}
        self.outbox: list[tuple[str, str, dict[str, Any]]] = []
        self._mutex = threading.RLock()
        self._property_locks: dict[str, threading.RLock] = {}

    def join(self, entry, envelope):
        with self._mutex:
            if any(
                row["property_id"] == entry["property_id"]
                and row["guest_id"] == entry["guest_id"]
                and row["check_in"] == entry["check_in"]
                and row["check_out"] == entry["check_out"]
                for row in self.entries.values()
            ):
                raise WaitlistAlreadyExists(entry["property_id"])
            row = {**entry, "status": "WAITING", "joined_at": datetime.now(UTC)}
            self.entries[row["waitlist_id"]] = row
            self.outbox.append(("waitlist.joined", row["property_id"], envelope))
            ahead = sum(
                item["status"] in {"WAITING", "OFFERING", "OFFERED", "RELEASING"}
                and item["property_id"] == row["property_id"]
                and item["check_in"] < row["check_out"]
                and item["check_out"] > row["check_in"]
                and (item["joined_at"], item["waitlist_id"]) < (row["joined_at"], row["waitlist_id"])
                for item in self.entries.values()
            )
            return {**row, "position": ahead + 1}

    def get(self, waitlist_id):
        row = self.entries.get(waitlist_id)
        return dict(row) if row else None

    def by_guest(self, guest_id, page, page_size):
        rows = sorted(
            (row for row in self.entries.values() if row["guest_id"] == guest_id),
            key=lambda row: (row["joined_at"], row["waitlist_id"]),
            reverse=True,
        )
        start = (page - 1) * page_size
        return {"entries": [dict(row) for row in rows[start : start + page_size]],
                "page": page, "page_size": page_size, "total": len(rows)}

    def leave(self, waitlist_id, guest_id):
        row = self.entries.get(waitlist_id)
        if row is None:
            raise WaitlistNotFound(waitlist_id)
        if row["guest_id"] != guest_id:
            raise PermissionError(waitlist_id)
        if row["status"] == "WAITING":
            row["status"] = "LEFT"
        elif row["status"] in {"OFFERING", "OFFERED"}:
            row["status"] = "RELEASING"
            row["offer_release_target"] = "LEFT"
        elif row["status"] in {"LEFT", "EXPIRED"}:
            return dict(row)
        elif row["status"] != "RELEASING":
            raise WaitlistConflict(f"Cannot leave a waitlist entry in state {row['status']}")
        return dict(row)

    def accept(self, waitlist_id, guest_id, key, now, envelope):
        row = self.entries.get(waitlist_id)
        if row is None:
            raise WaitlistNotFound(waitlist_id)
        if row["guest_id"] != guest_id:
            raise PermissionError(waitlist_id)
        if any(
            item["guest_id"] == guest_id
            and item.get("accept_idempotency_key") == key
            and item["waitlist_id"] != waitlist_id
            for item in self.entries.values()
        ):
            raise WaitlistIdempotencyConflict(key)
        if row["status"] == "ACCEPTED":
            if row["accept_idempotency_key"] != key:
                raise WaitlistConflict("This offer was already accepted with a different Idempotency-Key")
            return dict(row)
        if row["status"] != "OFFERED":
            raise WaitlistConflict(f"Cannot accept a waitlist entry in state {row['status']}")
        if row["offer_expires_at"] <= now:
            row.update(status="RELEASING", offer_release_target="EXPIRED", offer_release_reason="OFFER_TIMEOUT")
            return dict(row)
        row.update(status="ACCEPTED", accept_idempotency_key=key, accepted_at=now)
        self.outbox.append(("booking.requested", row["property_id"], envelope))
        return dict(row)

    @contextmanager
    def property_lock(self, property_id):
        with self._mutex:
            lock = self._property_locks.setdefault(property_id, threading.RLock())
        with lock:
            yield

    def claim_next(self, property_id, start_date, end_date, trigger_id, trace_id, excluded):
        candidates = sorted(
            (
                row
                for row in self.entries.values()
                if row["property_id"] == property_id
                and row["status"] == "WAITING"
                and row["check_in"] < end_date
                and row["check_out"] > start_date
                and row["waitlist_id"] not in excluded
            ),
            key=lambda row: (row["joined_at"], row["waitlist_id"]),
        )
        if not candidates:
            return None
        row = candidates[0]
        offer_id = "reservation-" + str(uuid.uuid4())
        row.update(
            status="OFFERING",
            offer_reservation_id=offer_id,
            offer_triggered_by_reservation_id=trigger_id,
            offer_trace_id=trace_id,
        )
        return dict(row)

    def offering_properties(self):
        return list({row["property_id"] for row in self.entries.values() if row["status"] == "OFFERING"})

    def offering(self, property_id):
        return [
            dict(row)
            for row in self.entries.values()
            if row["property_id"] == property_id and row["status"] == "OFFERING"
        ]

    def mark_offered(self, waitlist_id, offer_id, expires_at, envelope):
        row = self.entries[waitlist_id]
        if row["status"] != "OFFERING" or row["offer_reservation_id"] != offer_id:
            return False
        row.update(status="OFFERED", offer_expires_at=expires_at)
        self.outbox.append(("waitlist.offered", row["property_id"], envelope))
        return True

    def reset_offer(self, waitlist_id, offer_id):
        row = self.entries[waitlist_id]
        if row["status"] == "OFFERING" and row["offer_reservation_id"] == offer_id:
            row.update(
                status="WAITING",
                offer_reservation_id=None,
                offer_triggered_by_reservation_id=None,
                offer_trace_id=None,
            )

    def claim_expired(self, now):
        rows = []
        for row in self.entries.values():
            if row["status"] == "OFFERED" and row["offer_expires_at"] <= now:
                row.update(status="RELEASING", offer_release_target="EXPIRED", offer_release_reason="OFFER_TIMEOUT")
                rows.append(dict(row))
        return rows

    def releasing(self):
        return [dict(row) for row in self.entries.values() if row["status"] == "RELEASING"]

    def finish_release(self, waitlist_id, offer_id, envelope):
        row = self.entries.get(waitlist_id)
        if row is None or row["status"] != "RELEASING" or row.get("offer_reservation_id") != offer_id:
            return None
        target = row["offer_release_target"]
        row.update(status=target, offer_release_target=None)
        if target == "EXPIRED" and envelope:
            self.outbox.append(("waitlist.expired", row["property_id"], envelope))
        return dict(row)


class MemoryLedger:
    def __init__(self):
        self.held: dict[str, tuple[str, date, date]] = {}

    def reserve(self, property_id, reservation_id, check_in, check_out):
        existing = self.held.get(reservation_id)
        if existing:
            if existing != (property_id, check_in, check_out):
                raise ValueError("reservation id reused for a different stay")
            return
        for held_property, held_start, held_end in self.held.values():
            if held_property == property_id and check_in < held_end and check_out > held_start:
                raise DatesUnavailableError([check_in.isoformat()])
        self.held[reservation_id] = (property_id, check_in, check_out)

    def release(self, property_id, reservation_id):
        existing = self.held.get(reservation_id)
        if existing and existing[0] == property_id:
            del self.held[reservation_id]


class MemoryDirectory:
    def __init__(self, ledger, capacity=8):
        self.ledger = ledger
        self.capacity = capacity

    def get_property(self, property_id):
        return SimpleNamespace(status="ACTIVE", capacity=self.capacity)

    def dates_available(self, property_id, check_in, check_out):
        return not any(
            held_property == property_id and check_in < held_end and check_out > held_start
            for held_property, held_start, held_end in self.ledger.held.values()
        )


def build_service(now=None):
    repository = MemoryWaitlistRepository()
    ledger = MemoryLedger()
    ledger.held["reservation-cancelled-1"] = (
        "property-1",
        date(2099, 6, 1),
        date(2099, 6, 4),
    )
    directory = MemoryDirectory(ledger)
    service = WaitlistService(repository, directory, ledger, now or (lambda: datetime.now(UTC)))
    return service, repository, ledger


def join(service, guest_id, start=date(2099, 6, 1), end=date(2099, 6, 4), guest_count=2, trace_id="trace-join-0001"):
    claims = Claims(sub=guest_id, role="guest")
    body = WaitlistJoinRequest(
        property_id="property-1",
        check_in=start,
        check_out=end,
        guest_count=guest_count,
    )
    return service.join(claims, body, trace_id)


def cancellation(property_id="property-1", start="2099-06-01", end="2099-06-04"):
    return {
        "event_type": "booking.cancelled",
        "trace_id": "trace-cancel-0001",
        "payload": {
            "reservation_id": "reservation-cancelled-1",
            "property_id": property_id,
            "check_in": start,
            "check_out": end,
            "nights_released": True,
        },
    }


def test_join_rejects_available_dates_and_duplicates_and_persists_guest_count():
    service, repository, ledger = build_service()
    entry = join(service, "guest-1", guest_count=4)
    assert entry["position"] == 1
    assert entry["guest_count"] == 4
    assert repository.outbox[0][0] == "waitlist.joined"
    with pytest.raises(ApiError) as duplicate:
        join(service, "guest-1", guest_count=4)
    assert duplicate.value.code == "ALREADY_ON_WAITLIST"
    ledger.release("property-1", "reservation-cancelled-1")
    with pytest.raises(ApiError) as available:
        join(service, "guest-2")
    assert available.value.code == "VALIDATION_ERROR"


def test_cancellation_offer_is_fifo_idempotent_and_protects_the_hold_from_new_bookings():
    service, repository, ledger = build_service()
    first = join(service, "guest-1")
    second = join(service, "guest-2")
    assert first["position"] == 1
    assert second["position"] == 2
    worker = WaitlistWorker(repository, ledger)
    event = cancellation()
    ledger.release("property-1", "reservation-cancelled-1")
    worker.handle(event)
    worker.handle(event)
    first_row = repository.get(first["waitlist_id"])
    second_row = repository.get(second["waitlist_id"])
    assert first_row["status"] == "OFFERED"
    assert second_row["status"] == "WAITING"
    assert len([item for item in repository.outbox if item[0] == "waitlist.offered"]) == 1
    with pytest.raises(DatesUnavailableError):
        ledger.reserve("property-1", "reservation-new-booking", date(2099, 6, 1), date(2099, 6, 4))


def test_concurrent_duplicate_cancellations_create_only_one_overlapping_offer():
    service, repository, ledger = build_service()
    first = join(service, "guest-1")
    second = join(service, "guest-2")
    ledger.release("property-1", "reservation-cancelled-1")
    worker = WaitlistWorker(repository, ledger)
    event = cancellation()
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(worker.handle, [event] * 4))
    offered = [row for row in (repository.get(first["waitlist_id"]), repository.get(second["waitlist_id"]))
               if row["status"] == "OFFERED"]
    assert len(offered) == 1
    assert len([item for item in repository.outbox if item[0] == "waitlist.offered"]) == 1


def test_cancellation_before_release_is_retried_when_availability_release_arrives():
    service, repository, ledger = build_service()
    entry = join(service, "guest-1")
    ledger.held["reservation-cancelled-1"] = ("property-1", date(2099, 6, 1), date(2099, 6, 4))
    worker = WaitlistWorker(repository, ledger)
    worker.handle(cancellation())
    assert repository.get(entry["waitlist_id"])["status"] == "WAITING"
    ledger.release("property-1", "reservation-cancelled-1")
    worker.handle(
        {
            "event_type": "availability.updated",
            "trace_id": "trace-release-0001",
            "payload": {
                "property_id": "property-1",
                "start_date": "2099-06-01",
                "end_date": "2099-06-04",
                "action": "RELEASE",
                "source": "RESERVATION",
                "reservation_id": "reservation-cancelled-1",
            },
        }
    )
    assert repository.get(entry["waitlist_id"])["status"] == "OFFERED"


def test_offer_expiry_releases_hold_and_advances_fifo_queue():
    now = datetime(2099, 5, 1, tzinfo=UTC)
    service, repository, ledger = build_service(lambda: now)
    first = join(service, "guest-1")
    second = join(service, "guest-2")
    worker = WaitlistWorker(repository, ledger)
    worker.handle(cancellation())
    ledger.release("property-1", "reservation-cancelled-1")
    worker.handle(
        {
            "event_type": "availability.updated",
            "trace_id": "trace-release-0001",
            "payload": {
                "property_id": "property-1",
                "start_date": "2099-06-01",
                "end_date": "2099-06-04",
                "action": "RELEASE",
                "source": "RESERVATION",
                "reservation_id": "reservation-cancelled-1",
            },
        }
    )
    offer = repository.get(first["waitlist_id"])
    worker.sweep(offer["offer_expires_at"] + timedelta(seconds=1))
    assert repository.get(first["waitlist_id"])["status"] == "EXPIRED"
    assert repository.get(second["waitlist_id"])["status"] == "OFFERED"
    assert offer["offer_reservation_id"] not in ledger.held
    assert any(event_type == "waitlist.expired" for event_type, _, _ in repository.outbox)


def test_leave_during_offer_releases_the_hold_and_accept_uses_saved_guest_count():
    service, repository, ledger = build_service()
    entry = join(service, "guest-1", guest_count=5)
    second = join(service, "guest-2", guest_count=5)
    worker = WaitlistWorker(repository, ledger)
    ledger.release("property-1", "reservation-cancelled-1")
    worker.handle(cancellation())
    offered = repository.get(entry["waitlist_id"])
    left = service.leave(Claims(sub="guest-1", role="guest"), entry["waitlist_id"])
    assert left["status"] == "LEFT"
    assert offered["offer_reservation_id"] not in ledger.held
    worker.handle(
        {
            "event_type": "availability.updated",
            "trace_id": "trace-release-0002",
            "payload": {
                "property_id": "property-1",
                "start_date": "2099-06-01",
                "end_date": "2099-06-04",
                "action": "RELEASE",
                "source": "RESERVATION",
                "reservation_id": offered["offer_reservation_id"],
            },
        }
    )
    result = service.accept(
        Claims(sub="guest-2", role="guest"),
        second["waitlist_id"],
        "accept-key-0001",
        "trace-accept-0001",
    )
    assert result == {
        "reservation_id": repository.get(second["waitlist_id"])["offer_reservation_id"],
        "status": "PROCESSING",
    }
    request_event = next(event for event in repository.outbox if event[0] == "booking.requested")
    assert request_event[2]["payload"]["guest_count"] == 5
    for topic, _, envelope in repository.outbox:
        validate_envelope(envelope, topic)
    repeated = service.accept(
        Claims(sub="guest-2", role="guest"),
        second["waitlist_id"],
        "accept-key-0001",
        "trace-accept-replay",
    )
    assert repeated == result
    with pytest.raises(ApiError):
        service.accept(
            Claims(sub="guest-2", role="guest"),
            second["waitlist_id"],
            "different-key-0001",
            "trace-accept-other",
        )


def test_offer_only_applies_when_the_full_waitlisted_stay_can_be_reserved():
    service, repository, ledger = build_service()
    long_stay = join(service, "guest-1", end=date(2099, 6, 5))
    full_stay = join(service, "guest-2")
    ledger.held["other-booking"] = ("property-1", date(2099, 6, 4), date(2099, 6, 5))
    worker = WaitlistWorker(repository, ledger)
    worker.handle(cancellation())
    ledger.release("property-1", "reservation-cancelled-1")
    worker.handle(
        {
            "event_type": "availability.updated",
            "trace_id": "trace-release-0001",
            "payload": {
                "property_id": "property-1",
                "start_date": "2099-06-01",
                "end_date": "2099-06-04",
                "action": "RELEASE",
                "source": "RESERVATION",
                "reservation_id": "reservation-cancelled-1",
            },
        }
    )
    assert repository.get(long_stay["waitlist_id"])["status"] == "WAITING"
    assert repository.get(full_stay["waitlist_id"])["status"] == "OFFERED"


def test_accept_key_cannot_be_reused_for_another_waitlist_entry():
    service, repository, ledger = build_service()
    first = join(service, "guest-1", start=date(2099, 6, 1), end=date(2099, 6, 3))
    second = join(service, "guest-1", start=date(2099, 6, 3), end=date(2099, 6, 4))
    ledger.release("property-1", "reservation-cancelled-1")
    WaitlistWorker(repository, ledger).handle(cancellation())
    service.accept(Claims(sub="guest-1", role="guest"), first["waitlist_id"], "accept-key-0001", "trace-one-0001")
    with pytest.raises(ApiError) as reused:
        service.accept(
            Claims(sub="guest-1", role="guest"),
            second["waitlist_id"],
            "accept-key-0001",
            "trace-two-0001",
        )
    assert reused.value.code == "IDEMPOTENCY_KEY_REUSED"


def token(guest_id="guest-1", role="guest"):
    value = jwt.encode(
        {"sub": guest_id, "role": role, "exp": int(time.time()) + 600},
        "waitlist-test-secret-0123456789",
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {value}"}


def api_client(service):
    app = create_app("booking-service", readiness_checks={})
    app.state.settings = Settings(jwt_secret="waitlist-test-secret-0123456789")
    app.state.waitlist = service
    app.include_router(router)
    return TestClient(app, raise_server_exceptions=False)


def test_waitlist_routes_enforce_guest_auth_validation_and_return_statuses():
    service, repository, ledger = build_service()
    ledger.held["current"] = ("property-1", date(2099, 6, 1), date(2099, 6, 4))
    client = api_client(service)
    body = {
        "property_id": "property-1",
        "check_in": "2099-06-01",
        "check_out": "2099-06-04",
        "guest_count": 2,
    }
    assert client.post("/waitlist/join", json=body).status_code == 401
    assert client.post("/waitlist/join", json=body, headers=token(role="host")).status_code == 403
    joined = client.post("/waitlist/join", json=body, headers=token())
    assert joined.status_code == 201
    waitlist_id = joined.json()["data"]["waitlist_id"]
    listed = client.post("/waitlist/byGuest", json={}, headers=token()).json()["data"]
    assert listed["entries"][0]["waitlist_id"] == waitlist_id
    other_owner = client.post(
        "/waitlist/leave",
        json={"waitlist_id": waitlist_id},
        headers=token("guest-2"),
    )
    assert other_owner.status_code == 403
    ledger.release("property-1", "current")
    ledger.release("property-1", "reservation-cancelled-1")
    WaitlistWorker(repository, ledger).handle(
        {
            "event_type": "availability.updated",
            "trace_id": "trace-release-0001",
            "payload": {
                "property_id": "property-1",
                "start_date": "2099-06-01",
                "end_date": "2099-06-04",
                "action": "RELEASE",
                "source": "RESERVATION",
                "reservation_id": "current",
            },
        }
    )
    missing_key = client.post("/waitlist/accept", json={"waitlist_id": waitlist_id}, headers=token())
    assert missing_key.status_code == 422
    headers = {**token(), "Idempotency-Key": "accept-key-0001"}
    accepted = client.post("/waitlist/accept", json={"waitlist_id": waitlist_id}, headers=headers)
    assert accepted.status_code == 202, accepted.json()
    assert accepted.json()["data"]["status"] == "PROCESSING"
    replayed = client.post("/waitlist/accept", json={"waitlist_id": waitlist_id}, headers=headers)
    assert replayed.status_code == 202
    assert replayed.json()["data"]["reservation_id"] == accepted.json()["data"]["reservation_id"]
    leave_accepted = client.post("/waitlist/leave", json={"waitlist_id": waitlist_id}, headers=token())
    assert leave_accepted.status_code == 409


def test_production_wiring_gives_the_waitlist_service_a_ledger():
    """The service-level tests above build WaitlistService by hand. `create_booking_app` is how it runs, and it once
    passed the raw `ledger` argument (None by default), so leaving an active offer or accepting an expired one crashed."""
    from app.main import create_booking_app

    app = create_booking_app(waitlist_repo=MemoryWaitlistRepository())
    ledger = app.state.waitlist._ledger
    assert ledger is not None and callable(getattr(ledger, "release", None))
