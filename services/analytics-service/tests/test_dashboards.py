"""Account dashboard behavior, using independent small reservation and event fixtures."""
from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from event_contracts import get_registry, sample_envelope
from fakes import MemoryStore
from fastapi.testclient import TestClient
from test_ingest import FakeKafka, bearer, make_app

NOW = datetime(2026, 11, 27, 12, tzinfo=UTC)


def event(kind, when=NOW, key=None, actor="host-one", **payload):
    envelope = sample_envelope(kind, actor_id=actor)
    envelope["payload"].update(payload)
    return {**envelope, "timestamp": when, "idempotency_key": key or uuid4().hex,
            "topic": get_registry().topic_for_event_type(kind), "malformed": False, "is_dlq": False}


def reservation(rid, status="CONFIRMED", created="2026-11-27T00:00:00Z", **fields):
    return {"reservation_id": rid, "property_id": "property-one", "guest_id": "guest-one", "host_id": "host-one",
            "booking_datetime": created, "status": status, "check_in": "2026-11-26", "check_out": "2026-11-28",
            "price_breakdown": {"nightly_price": 100.10, "total": 249.99}, **fields}


class Snapshots:
    def __init__(self):
        self.bookings, self.properties, self.calls = [], [], []
        self.down = False

    async def guest(self, owner, token, trace_id):
        self.calls.append((owner, token, trace_id))
        if self.down:
            raise RuntimeError("booking unavailable")
        return self.bookings

    async def host(self, owner, token, trace_id):
        self.calls.append((owner, token, trace_id))
        if self.down:
            raise RuntimeError("property unavailable")
        return self.properties, self.bookings


class Store(MemoryStore):
    def __init__(self):
        super().__init__()
        self.reads = []

    def dashboard_events(self, owner, role, property_ids, now):
        self.reads.append((owner, role, property_ids, now))
        if self.down:
            raise RuntimeError("mongo unavailable")
        return self.events


def make():
    store, snapshots = Store(), Snapshots()
    app = make_app(FakeKafka(), [], store)
    app.state.snapshots, app.state.clock = snapshots, lambda: NOW
    return TestClient(app, raise_server_exceptions=False), store, snapshots


@pytest.mark.parametrize("role", ["guest", "host"])
def test_self_authorization_precedes_every_snapshot_and_storage_read(role):
    client, store, snapshots = make()
    url = f"/analytics/{role}/dashboard?{role}_id={role}-one"
    assert client.get(url).status_code == 401
    for sub, caller_role in [(f"{role}-two", role), (f"{role}-one", "service"), (f"{role}-one", "wrong")]:
        response = client.get(url, headers=bearer(sub, caller_role))
        assert response.status_code == 403 and response.json()["error"]["code"] == "NOT_OWNER"
    assert snapshots.calls == [] and store.reads == []


def test_guest_calendar_statuses_replays_old_task_anchors_and_score_not_confidence():
    client, store, snapshots = make()
    snapshots.bookings = [reservation("r1"), reservation("r2", "CANCELLED"),
                          reservation("r3", "EXPIRED", created="2026-01-01T00:00:00Z")]
    old = NOW - timedelta(days=40)
    saved = event("property.saved", guest_id="guest-one", action="saved")
    final = event("ai.results.final", task_id="task-one", recommended_property_id="property-one", confidence=0.99)
    store.events = [saved, saved, {**saved, "topic": "property.saved.dlq"},
                    event("property.saved", guest_id="guest-two", action="saved"),
                    event("property.saved", NOW + timedelta(seconds=1), guest_id="guest-one"),
                    event("property.saved", guest_id="guest-one", action="unsaved"),
                    event("property.saved", guest_id="guest-one", action="bogus"),
                    event("ai.requests.created", old, task_id="task-one", guest_id="guest-one"),
                    event("debate.round.0.opinion", old + timedelta(seconds=10), task_id="task-one", agent="matcher",
                          ranking=[{"property_id": "property-one", "score": 0.65}]), final, final,
                    event("ai.results.approval", task_id="task-one", approval_id="approval-one",
                          decided_by="guest-one", decision="EDITED")]
    headers = {**bearer("guest-one", "guest"), "X-Trace-Id": "trace-dashboard-test"}
    response = client.get("/analytics/guest/dashboard?guest_id=guest-one&days=2", headers=headers)
    assert response.status_code == 200, response.text
    assert response.json()["data"] == {
        "bookings_by_day": [{"date": "2026-11-26", "count": 0}, {"date": "2026-11-27", "count": 2}],
        "reservation_status_summary": {"PENDING": 0, "CONFIRMED": 1, "DECLINED": 0, "REJECTED": 0,
                                       "CANCELLED": 1, "EXPIRED": 1},
        "saved_activity": [{"date": "2026-11-26", "saved": 0, "unsaved": 0},
                           {"date": "2026-11-27", "saved": 1, "unsaved": 1}],
        "avg_match_score": 0.65, "recommendation_approvals": {"APPROVED_AS_IS": 0, "EDITED": 1, "REJECTED": 0},
    }
    assert snapshots.calls == [("guest-one", headers["Authorization"].split()[1], "trace-dashboard-test")]


def test_host_current_stays_decimal_revenue_activity_funnel_and_first_human_response():
    client, store, snapshots = make()
    snapshots.properties = [{"property_id": "property-one", "nightly_price": 200},
                            {"property_id": "property-two", "nightly_price": 300}]
    snapshots.bookings = [reservation("r1", created="2026-10-01T00:00:00Z"),
                          reservation("r2", "CANCELLED"), reservation("r3", "PENDING")]
    start = datetime(2026, 11, 25, 23, 30, tzinfo=UTC)
    reply = start + timedelta(minutes=60)
    reviewed = event("review.created", host_id="host-one", property_id="property-one", review_id="review-one", rating=4)
    approval = event("booking.approved", reply, reservation_id="r1", property_id="property-one",
                     host_id="host-one", approved_by="host-one", instant_book=False)
    store.events = [reviewed, reviewed, approval, approval,
                    event("property.viewed", property_id="property-one", host_id="host-one"),
                    event("property.saved", property_id="property-one", guest_id="guest-two", action="saved"),
                    event("booking.requested", start, reservation_id="r1", property_id="property-one"),
                    event("booking.requested", reservation_id="r2", property_id="property-one"),
                    event("booking.approved", reservation_id="instant", property_id="property-one",
                          host_id="host-one", approved_by="system-instant-book", instant_book=True),
                    event("message.sent", start, thread_id="thread-one", message_id="m1", property_id="property-one",
                          sender_role="guest", sender_id="guest-one", receiver_id="host-one"),
                    event("message.sent", start + timedelta(minutes=20), thread_id="thread-one", message_id="m2",
                          property_id="property-one", sender_role="host", sender_id="host-one", receiver_id="guest-one"),
                    event("message.sent", reply, thread_id="thread-one", message_id="m3", property_id="property-one",
                          sender_role="host", sender_id="host-one", receiver_id="guest-one")]
    response = client.get("/analytics/host/dashboard?host_id=host-one&days=2", headers=bearer("host-one", "host"))
    assert response.status_code == 200, response.text
    assert response.json()["data"] == {
        "funnel": {"views": 1, "saves": 1, "requests": 1, "approved": 2,
                   "conversion": {"view_to_request": 1.0, "request_to_approved": 2.0}},
        "occupancy_rate": 0.5, "avg_nightly_price": 250.0,
        "revenue_trend": [{"date": "2026-11-26", "amount": 100.1}, {"date": "2026-11-27", "amount": 100.1}],
        "cancellations": {"count": 1, "rate": 0.5},
        "rating_trend": [{"date": "2026-11-26", "avg": None}, {"date": "2026-11-27", "avg": 4.0}],
        "response_time": {"avg_minutes": 60.0, "p50_minutes": 60.0},
    }


@pytest.mark.parametrize("role", ["guest", "host"])
def test_empty_averages_days_validation_and_dependency_failures(role):
    client, store, snapshots = make()
    url, headers = f"/analytics/{role}/dashboard?{role}_id={role}-one", bearer(f"{role}-one", role)
    for days in (0, 91, "x"):
        assert client.get(f"{url}&days={days}", headers=headers).status_code == 422
    response = client.get(url, headers=headers)
    assert response.status_code == 200
    data = response.json()["data"]
    if role == "guest":
        assert data["avg_match_score"] is None and len(data["bookings_by_day"]) == 30
    else:
        assert data["occupancy_rate"] is None and data["avg_nightly_price"] is None
        assert data["response_time"] == {"avg_minutes": None, "p50_minutes": None}
        assert data["cancellations"] == {"count": 0, "rate": None}
    snapshots.down = True
    response = client.get(url, headers=headers)
    assert response.status_code == 503 and response.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
    snapshots.down, store.down = False, True
    assert client.get(url, headers=headers).status_code == 503


def test_save_changes_are_distinct_and_future_or_foreign_activity_is_excluded():
    client, store, snapshots = make()
    snapshots.bookings = [reservation("today"), reservation("today"),
                          reservation("future", created="2026-11-27T12:00:01Z"),
                          reservation("foreign", guest_id="guest-two")]
    saved = event("property.saved", key="save-change-1", guest_id="guest-one", action="saved")
    store.events = [saved, {**saved, "malformed": True},
                    event("property.saved", key="save-change-2", guest_id="guest-one", action="unsaved"),
                    event("property.saved", key="save-change-3", guest_id="guest-one", action="saved"),
                    event("ai.requests.created", task_id="foreign-task", guest_id="guest-two"),
                    event("ai.results.approval", task_id="foreign-task", decided_by="guest-one", decision="EDITED")]
    data = client.get("/analytics/guest/dashboard?guest_id=guest-one&days=1",
                      headers=bearer("guest-one", "guest")).json()["data"]
    assert data["bookings_by_day"] == [{"date": "2026-11-27", "count": 1}]
    assert data["saved_activity"] == [{"date": "2026-11-27", "saved": 2, "unsaved": 1}]
    assert data["recommendation_approvals"]["EDITED"] == 0


def test_host_counts_first_human_reply_with_old_start_including_threads_without_property():
    client, store, snapshots = make()
    snapshots.properties = [{"property_id": "property-one", "nightly_price": 100}]
    start = datetime(2026, 11, 25, 23, 50, tzinfo=UTC)
    store.events = [
        event("message.sent", start - timedelta(minutes=5), thread_id="thread-one", message_id="before",
              property_id=None, sender_role="host", sender_id="host-one", receiver_id="guest-one"),
        event("message.sent", start, thread_id="thread-one", message_id="start", property_id=None,
              sender_role="guest", sender_id="guest-one", receiver_id="host-one"),
        event("message.sent", start + timedelta(minutes=30), thread_id="thread-one", message_id="reply",
              property_id=None, sender_role="host", sender_id="host-one", receiver_id="guest-one"),
        event("message.sent", start + timedelta(minutes=60), thread_id="thread-one", message_id="later",
              property_id=None, sender_role="host", sender_id="host-one", receiver_id="guest-one"),
        event("booking.requested", start, reservation_id="automatic", property_id="property-one"),
        event("booking.declined", reservation_id="automatic", property_id="property-one", host_id="host-one",
              reason_code="DATES_NO_LONGER_AVAILABLE", actor="svc-booking-worker"),
    ]
    data = client.get("/analytics/host/dashboard?host_id=host-one&days=2",
                      headers=bearer("host-one", "host")).json()["data"]
    assert data["response_time"] == {"avg_minutes": 30.0, "p50_minutes": 30.0}


def test_complete_endpoint_deadline_includes_event_store_after_snapshot():
    client, store, _ = make()

    def slow_events(*_args):
        time.sleep(3.5)
        return []

    store.dashboard_events = slow_events
    with client:
        started = time.monotonic()
        response = client.get("/analytics/guest/dashboard?guest_id=guest-one", headers=bearer("guest-one", "guest"))
        elapsed = time.monotonic() - started
        assert response.status_code == 503 and response.json()["error"]["code"] == "DEPENDENCY_UNAVAILABLE"
        assert 2.8 < elapsed < 3.3


def test_observed_day_is_utc_even_when_bson_adapter_supplies_an_offset_datetime():
    client, store, _ = make()
    store.events = [event("property.saved", datetime.fromisoformat("2026-11-27T00:10:00+05:30"),
                          guest_id="guest-one", action="saved")]
    data = client.get("/analytics/guest/dashboard?guest_id=guest-one&days=2",
                      headers=bearer("guest-one", "guest")).json()["data"]
    assert data["saved_activity"] == [{"date": "2026-11-26", "saved": 1, "unsaved": 0},
                                     {"date": "2026-11-27", "saved": 0, "unsaved": 0}]
