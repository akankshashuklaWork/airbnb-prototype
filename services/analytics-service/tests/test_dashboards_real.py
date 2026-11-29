"""Account isolation and independent metric checks against an owned real Mongo database."""
from __future__ import annotations

import os
from datetime import timedelta
from uuid import uuid4

import pytest
from app.store.mongo import MongoStore
from fastapi.testclient import TestClient
from pymongo import MongoClient
from test_dashboards import NOW, Snapshots, event, reservation
from test_ingest import FakeKafka, bearer, make_app


@pytest.fixture
def database():
    client = MongoClient(os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018"),
                         serverSelectionTimeoutMS=1500, tz_aware=True)
    try:
        client.admin.command("ping")
    except Exception as exc:
        client.close()
        pytest.skip(f"MongoDB unavailable: {exc}")
    name = f"analytics_dashboard_{uuid4().hex}"
    try:
        yield client[name]
    finally:
        client.drop_database(name)
        client.close()


def test_two_accounts_equal_independent_counts_and_old_task_relationships(database):
    records = []
    for owner, saves, rating in [("one", 2, 5), ("two", 3, 2)]:
        records.extend(event("property.saved", key=f"{owner}-save-{i}", guest_id=f"guest-{owner}",
                             property_id=f"property-{owner}", action="saved") for i in range(saves))
        records += [
            event("review.created", review_id=f"review-{owner}", property_id=f"property-{owner}",
                  host_id=f"host-{owner}", rating=rating),
            event("ai.requests.created", NOW - timedelta(days=40), task_id=f"task-{owner}", guest_id=f"guest-{owner}"),
            event("debate.round.0.opinion", NOW - timedelta(days=39), task_id=f"task-{owner}", agent="matcher",
                  ranking=[{"property_id": f"property-{owner}", "score": rating / 10}]),
            event("ai.results.final", task_id=f"task-{owner}", recommended_property_id=f"property-{owner}"),
        ]
    database.event_log.insert_many(records)
    # A malformed payload and a wrong canonical topic must not become observed saves.
    database.event_log.insert_many([
        event("property.saved", guest_id="guest-one", action="invalid"),
        {**event("property.saved", guest_id="guest-one"), "topic": "property.saved.dlq"},
        event("property.saved", NOW + timedelta(days=1), guest_id="guest-one"),
    ])
    store = MongoStore(database)
    snapshots = Snapshots()
    app = make_app(FakeKafka(), [], store)
    app.state.snapshots, app.state.clock = snapshots, lambda: NOW
    client = TestClient(app)
    for owner, saves, rating in [("one", 2, 5), ("two", 3, 2)]:
        snapshots.bookings = [reservation(f"r-{owner}", guest_id=f"guest-{owner}", host_id=f"host-{owner}",
                                          property_id=f"property-{owner}")]
        guest = client.get(f"/analytics/guest/dashboard?guest_id=guest-{owner}&days=1",
                           headers=bearer(f"guest-{owner}", "guest")).json()["data"]
        independent = database.event_log.count_documents({"event_type": "property.saved", "topic": "property.saved",
                                                          "payload.guest_id": f"guest-{owner}",
                                                          "payload.action": "saved", "timestamp": {"$lte": NOW}})
        assert guest["saved_activity"][0]["saved"] == independent == saves
        assert guest["avg_match_score"] == rating / 10
        assert guest["bookings_by_day"][0]["count"] == 1
        snapshots.properties = [{"property_id": f"property-{owner}", "nightly_price": 80}]
        host = client.get(f"/analytics/host/dashboard?host_id=host-{owner}&days=1",
                          headers=bearer(f"host-{owner}", "host")).json()["data"]
        independent_rating = list(database.event_log.aggregate([
            {"$match": {"event_type": "review.created", "payload.host_id": f"host-{owner}"}},
            {"$group": {"_id": None, "avg": {"$avg": "$payload.rating"}}},
        ]))[0]["avg"]
        assert host["rating_trend"][0]["avg"] == independent_rating == rating
        assert host["funnel"]["saves"] == saves
        assert host["occupancy_rate"] == 1.0 and host["revenue_trend"][0]["amount"] == 100.1


def test_store_loads_old_message_start_and_foreign_task_owner_for_decision_check(database):
    database.event_log.insert_many([
        event("message.sent", NOW - timedelta(days=40), message_id="first", thread_id="thread-one",
              sender_id="guest-one", receiver_id="host-one", sender_role="guest", property_id=None),
        event("message.sent", message_id="reply", thread_id="thread-one", sender_id="host-one",
              receiver_id="guest-one", sender_role="host", property_id=None),
        event("ai.requests.created", NOW - timedelta(days=40), guest_id="guest-two", task_id="task-foreign"),
        event("ai.results.approval", task_id="task-foreign", decided_by="guest-one", approval_id="approval-foreign"),
    ])
    store = MongoStore(database)
    host = store.dashboard_events("host-one", "host", [], NOW)
    assert {r["payload"]["message_id"] for r in host} == {"first", "reply"}
    guest = store.dashboard_events("guest-one", "guest", [], NOW)
    assert {r["event_type"] for r in guest} == {"ai.requests.created", "ai.results.approval"}
