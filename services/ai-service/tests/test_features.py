"""The risk signals computed from booking and review events (replaces the synthetic seed for real properties)."""
from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from app.agents.risk import _evaluate_signals
from app.features.handler import FeatureBuilder
from app.features.rules import SOURCE, complaint_in, host_signals
from app.features.store import MongoFeatureStore

NOW = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize("text", [
    "The room was dirty and the sheets had stains.", "It was not very clean.", "Smelly bathroom, bugs in the kitchen",
    "wasn't clean at all", "Bed bugs!",
])
def test_cleanliness_complaints_are_recognised(text):
    assert complaint_in(text) is True


@pytest.mark.parametrize("text", [
    "Spotless and very clean, lovely host.", "Not dirty at all, great stay.", "Clean, quiet, close to everything.", "", None,
])
def test_praise_and_missing_text_are_not_complaints(text):
    assert complaint_in(text) is False


def reservation(rid, *, asked=0.0, decision=None, after=None, instant=False, reason=None, cancelled_by=None,
                previous=None):
    requested = NOW - timedelta(hours=asked)
    row = {"reservation_id": rid, "host_id": "host-1", "property_id": "p1", "requested_at": requested}
    if decision:
        row |= {"decision": decision, "decided_at": requested + timedelta(minutes=after), "instant_book": instant,
                "reason_code": reason}
    if cancelled_by:
        row |= {"cancelled_by": cancelled_by, "previous_status": previous}
    return row


def test_cancellations_are_host_cancelled_confirmed_stays_over_all_stays():
    rows = [reservation(f"r{i}", asked=100, decision="APPROVED", after=30) for i in range(4)]
    rows[0] |= {"cancelled_by": "host", "previous_status": "CONFIRMED"}
    rows[1] |= {"cancelled_by": "guest", "previous_status": "CONFIRMED"}   # the guest cancelled: not the host's fault
    signals = host_signals(rows, NOW)
    assert signals["host_stay_count"] == 4 and signals["host_cancel_rate"] == 0.25


def test_response_time_and_rate_count_only_replies_by_hand_and_requests_left_waiting():
    rows = [
        reservation("a", asked=100, decision="APPROVED", after=30),                       # 30 minutes
        reservation("b", asked=100, decision="DECLINED", after=90, reason="HOST_DECLINED"),   # 90 minutes
        reservation("c", asked=100, decision="APPROVED", after=2000),                    # answered, but after 24 hours
        reservation("d", asked=100, decision="APPROVED", after=1, instant=True),          # instant book: not a reply
        reservation("e", asked=100, decision="DECLINED", after=1, reason="DATES_NO_LONGER_AVAILABLE"),  # the system
        reservation("f", asked=30),                                                       # waiting 30 hours: counts
        reservation("g", asked=5),                                                        # waiting 5 hours: not yet
        reservation("h", asked=30, cancelled_by="guest", previous="PENDING"),             # withdrawn: left out
    ]
    signals = host_signals(rows, NOW)
    assert signals["response_sample_count"] == 4                      # a, b, c and the one still waiting
    assert signals["response_time"] == 90                              # median of 30, 90, 2000
    assert signals["response_rate"] == 50.0                            # a and b of the four


def test_a_host_with_nothing_recorded_has_no_figures_to_judge():
    signals = host_signals([], NOW)
    assert (signals["host_stay_count"], signals["response_sample_count"]) == (0, 0)


class Reviews:
    def __init__(self, texts):
        self.texts = texts

    def read(self, review_id):
        value = self.texts[review_id]
        return value if isinstance(value, dict) else {"review_id": review_id, "review_text": value}


class MemoryStore:
    def __init__(self):
        self.reservations, self.reviews, self.documents = {}, {}, {}

    def upsert_reservation(self, reservation_id, fields):
        self.reservations.setdefault(reservation_id, {}).update(fields)

    def upsert_review(self, review_id, fields):
        self.reviews.setdefault(review_id, {}).update(fields)

    def reservations_of_host(self, host_id):
        return [dict(r) for r in self.reservations.values() if r.get("host_id") == host_id]

    def reviews_of_property(self, property_id):
        return [dict(r) for r in self.reviews.values() if r.get("property_id") == property_id]

    def write_features(self, document):
        self.documents[document["property_id"]] = document


def event(event_type, at, **payload):
    return {"event_type": event_type, "timestamp": at.isoformat().replace("+00:00", "Z"), "payload": payload}


def history():
    t0 = NOW - timedelta(days=3)
    events = []
    for i in range(6):
        ask = t0 + timedelta(hours=i)
        base = {"reservation_id": f"r{i}", "property_id": "p1", "host_id": "host-1"}
        events.append(event("booking.pending", ask, **base))
        events.append(event("booking.approved", ask + timedelta(minutes=20), instant_book=False, **base))
    events.append(event("booking.cancelled", t0 + timedelta(days=1), reservation_id="r0", property_id="p1",
                        host_id="host-1", cancelled_by="host", previous_status="CONFIRMED"))
    for i in range(5):
        events.append(event("review.created", t0 + timedelta(hours=10 + i), review_id=f"v{i}", property_id="p1",
                            host_id="host-1", rating=2 if i < 2 else 5))
    return events


TEXTS = {"v0": "Dirty bathroom", "v1": "It was not clean", "v2": "Lovely", "v3": "Great", "v4": "Very clean"}


def test_the_builder_turns_events_into_the_document_the_risk_agent_reads():
    store = MemoryStore()
    builder = FeatureBuilder(store, Reviews(TEXTS), clock=lambda: NOW)
    for item in history():
        builder.handle(item)
    document = store.documents["p1"]
    assert document["source"] == SOURCE and document["host_id"] == "host-1"
    assert (document["host_stay_count"], document["host_cancel_rate"]) == (6, round(1 / 6, 4))
    assert (document["cleanliness_review_count"], document["cleanliness_complaint_rate"]) == (5, 0.4)
    assert (document["response_sample_count"], document["response_time"], document["response_rate"]) == (6, 20, 100.0)


def test_a_low_cleanliness_score_counts_even_when_the_text_does_not_complain():
    store = MemoryStore()
    reviews = Reviews({"v": {"review_text": "Nice location.", "categories": {"cleanliness": 2}},
                       "w": {"review_text": "Nice location.", "categories": {"cleanliness": 4}}})
    builder = FeatureBuilder(store, reviews, clock=lambda: NOW)
    for review_id in ("v", "w"):
        builder.handle(event("review.created", NOW, review_id=review_id, property_id="p1", host_id="host-1", rating=3))
    assert (store.reviews["v"]["complaint"], store.reviews["w"]["complaint"]) == (True, False)


def test_the_same_events_again_or_out_of_order_give_the_same_document():
    first = MemoryStore()
    builder = FeatureBuilder(first, Reviews(TEXTS), clock=lambda: NOW)
    for item in history():
        builder.handle(item)
    second = MemoryStore()
    builder = FeatureBuilder(second, Reviews(TEXTS), clock=lambda: NOW)
    for item in [*reversed(history()), *history()]:
        builder.handle(item)
    assert second.documents == first.documents


def test_the_risk_agent_flags_what_the_events_show_and_asks_for_more_when_there_is_too_little():
    store = MemoryStore()
    builder = FeatureBuilder(store, Reviews(TEXTS), clock=lambda: NOW)
    for item in history():
        builder.handle(item)
    item = {"property_id": "p1", "amenities": ["wifi"], "nightly_price": 100}
    signals = {s["name"]: s for s in _evaluate_signals(item, store.documents["p1"], set(), 100.0, 100.0)}
    assert signals["repeated_host_cancellations"]["status"] == "FLAGGED"      # 1 of 6 is above 10%
    assert signals["cleanliness_complaints"]["status"] == "FLAGGED"            # 2 of 5 reviews
    assert signals["unresponsive_host"]["status"] == "CLEAR"
    thin = dict(store.documents["p1"], response_sample_count=2)
    again = {s["name"]: s for s in _evaluate_signals(item, thin, set(), 100.0, 100.0)}
    assert again["unresponsive_host"]["status"] == "INSUFFICIENT_DATA"


@pytest.fixture()
def database():
    from pymongo import MongoClient

    try:
        url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
        client = MongoClient(url, serverSelectionTimeoutMS=1500, tz_aware=True)
        client.admin.command("ping")
    except Exception as exc:
        pytest.skip(f"MongoDB not reachable: {exc}")
    name = f"features_test_{uuid.uuid4().hex[:8]}"
    yield client[name]
    client.drop_database(name)
    client.close()


def test_mongo_replaces_synthetic_documents_keeps_other_sources_and_shares_host_figures(database):
    store = MongoFeatureStore(database)
    store.ensure_indexes()
    database["property_features"].insert_many([
        {"property_id": "p1", "host_id": "host-1", "source": "synthetic-seed", "host_cancel_rate": 0.9},
        {"property_id": "p2", "host_id": "host-1", "source": SOURCE, "host_cancel_rate": 0.9, "host_stay_count": 99},
        {"property_id": "p3", "host_id": "host-1", "source": "b5-constructed", "host_cancel_rate": 0.9},
    ])
    builder = FeatureBuilder(store, Reviews(TEXTS), clock=lambda: NOW)
    for item in history():
        builder.handle(item)
    rows = {r["property_id"]: r for r in database["property_features"].find({}, {"_id": 0})}
    assert rows["p1"]["source"] == SOURCE and rows["p1"]["host_cancel_rate"] == round(1 / 6, 4)
    assert rows["p2"]["host_cancel_rate"] == round(1 / 6, 4) and rows["p2"]["host_stay_count"] == 6   # host figures follow
    assert rows["p3"]["source"] == "b5-constructed" and rows["p3"]["host_cancel_rate"] == 0.9         # left alone
    assert database["feature_reservations"].count_documents({}) == 6 and database["feature_reviews"].count_documents({}) == 5
