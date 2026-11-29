import importlib.util
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import httpx
import pymysql
import pytest
from event_contracts import make_envelope, validate_envelope
from platform_kit import Outcome, StepLogger, TransientError

SPEC = importlib.util.spec_from_file_location("property_rating", Path(__file__).parents[1] / "property_rating.py")
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)
QUIET = StepLogger("rating-test", sink=lambda _: None)


class Message:
    def __init__(self, envelope):
        self.raw = json.dumps(envelope).encode() if isinstance(envelope, dict) else envelope

    def topic(self): return "review.created"
    def partition(self): return 0
    def offset(self): return 0
    def value(self): return self.raw


def event(property_id, rating=5):
    review_id = "review-" + uuid4().hex
    return make_envelope("review.created", "review", review_id, {
        "review_id": review_id, "reservation_id": "reservation-" + uuid4().hex,
        "property_id": property_id, "guest_id": "guest-test", "host_id": "host-test", "rating": rating,
    }, actor_id="guest-test", idempotency_key="review.created-" + review_id)


@pytest.fixture
def property_row():
    try:
        conn = worker.connect()
    except pymysql.err.OperationalError as exc:
        pytest.skip(f"MySQL not reachable: {exc}")
    property_id, group = "property-" + uuid4().hex, "rating-test-" + uuid4().hex
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO properties (property_id,host_id,title,description,property_type,address_line,city,state,"
            "capacity,bedrooms,bathrooms,nightly_price) VALUES (%s,'host-test','Review test','Test',"
            "'ROOM','1 Test St','Test','CA',1,1,1,100)", (property_id,),
        )
    conn.commit()
    conn.close()
    try:
        yield property_id, group
    finally:
        conn = worker.connect()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM processed_events WHERE consumer_group=%s", (group,))
            cur.execute("DELETE FROM properties WHERE property_id=%s", (property_id,))
        conn.commit()
        conn.close()


def state(property_id, group):
    conn = worker.connect()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT rating,review_count FROM properties WHERE property_id=%s", (property_id,))
            row = cur.fetchone()
            cur.execute("SELECT COUNT(*) FROM processed_events WHERE consumer_group=%s", (group,))
            return row, cur.fetchone()[0]
    finally:
        conn.close()


def processor(property_row, reader, dead_letters=None):
    def publish(topic, envelope):
        validate_envelope(envelope, topic)
        if dead_letters is not None:
            dead_letters.append((topic, envelope))
    return worker.build_processor(worker.connect, reader, publish, group=property_row[1],
                                  step_logger=QUIET, sleep=lambda _: None)


def test_replay_does_not_refetch_or_increment_and_later_event_refreshes(property_row):
    property_id, group = property_row
    aggregate = {"count": 1, "average": 1}
    calls = []

    def read(pid, trace):
        calls.append((pid, trace))
        return aggregate.copy()

    first, later = event(property_id, 1), event(property_id, 5)
    proc = processor(property_row, read)
    assert proc.process(Message(first)) == Outcome.PROCESSED
    aggregate.update(count=2, average=3)
    assert proc.process(Message(first)) == Outcome.DUPLICATE_SKIPPED
    assert state(property_id, group) == ((Decimal("1.00"), 1), 1)
    assert proc.process(Message(later)) == Outcome.PROCESSED
    assert state(property_id, group) == ((Decimal("3.00"), 2), 2)
    assert calls == [(property_id, first["trace_id"]), (property_id, later["trace_id"])]


def test_summary_failure_rolls_back_marker_then_replay_succeeds(property_row):
    property_id, group = property_row
    created = event(property_id)

    def unavailable(*_):
        raise TransientError("review service unavailable")

    with pytest.raises(TransientError):
        worker.apply_review(worker.connect, created, unavailable, group)
    assert state(property_id, group) == ((Decimal("0.00"), 0), 0)
    assert worker.apply_review(worker.connect, created, lambda *_: {"count": 1, "average": 5}, group)
    assert state(property_id, group) == ((Decimal("5.00"), 1), 1)


def test_exhausted_summary_failure_dead_letters_and_can_be_replayed(property_row):
    property_id, group = property_row
    created, dead_letters, calls = event(property_id), [], []

    def unavailable(*_):
        calls.append(True)
        raise TransientError("review service unavailable")

    proc = processor(property_row, unavailable, dead_letters)
    assert proc.process(Message(created)) == Outcome.DLQ
    assert len(calls) == proc.max_attempts
    assert dead_letters[0][1]["payload"]["failure_class"] == "TRANSIENT_EXHAUSTED"
    assert state(property_id, group) == ((Decimal("0.00"), 0), 0)
    recovered = processor(property_row, lambda *_: {"count": 1, "average": 5})
    assert recovered.process(Message(created)) == Outcome.PROCESSED
    assert state(property_id, group) == ((Decimal("5.00"), 1), 1)


def test_write_failure_rolls_back_rating_and_marker(property_row):
    property_id, group = property_row
    created = event(property_id)

    class FailCommit:
        def __init__(self):
            self.conn = worker.connect()

        def __getattr__(self, name):
            return getattr(self.conn, name)

        def commit(self):
            raise RuntimeError("injected commit failure")

    with pytest.raises(RuntimeError, match="commit failure"):
        worker.apply_review(FailCommit, created, lambda *_: {"count": 1, "average": 5}, group)
    assert state(property_id, group) == ((Decimal("0.00"), 0), 0)
    assert worker.apply_review(worker.connect, created, lambda *_: {"count": 1, "average": 5}, group)
    assert state(property_id, group) == ((Decimal("5.00"), 1), 1)


def test_duplicate_workers_apply_one_atomic_refresh(property_row):
    property_id, group = property_row
    created, start, calls = event(property_id), threading.Barrier(10), []

    def read(*_):
        calls.append(True)
        return {"count": 1, "average": 5}

    def apply(_):
        start.wait(timeout=10)
        return worker.apply_review(worker.connect, created, read, group)

    with ThreadPoolExecutor(max_workers=10) as pool:
        assert sorted(pool.map(apply, range(10))) == [False] * 9 + [True]
    assert state(property_id, group) == ((Decimal("5.00"), 1), 1)
    assert len(calls) == 1


def test_distinct_events_fetch_summary_only_after_property_lock(property_row):
    property_id, group = property_row
    first_fetch, release_fetch, second_fetch = threading.Event(), threading.Event(), threading.Event()

    def older(*_):
        first_fetch.set()
        assert release_fetch.wait(10)
        return {"count": 1, "average": 1}

    def newer(*_):
        second_fetch.set()
        return {"count": 2, "average": 3}

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(worker.apply_review, worker.connect, event(property_id, 1), older, group)
        assert first_fetch.wait(10)
        second = pool.submit(worker.apply_review, worker.connect, event(property_id, 5), newer, group)
        try:
            assert not second_fetch.wait(0.2), "the later request fetched before obtaining the row lock"
        finally:
            release_fetch.set()
        assert first.result(timeout=10) and second.result(timeout=10)
    assert state(property_id, group) == ((Decimal("3.00"), 2), 2)


def test_two_thousand_review_aggregate_does_not_reuse_rounded_rating(property_row):
    property_id, group = property_row
    conn = worker.connect()
    with conn.cursor() as cur:
        cur.execute("UPDATE properties SET rating=1,review_count=1000 WHERE property_id=%s", (property_id,))
    conn.commit()
    conn.close()
    ratings = [1] * 1000 + [5] * 1000
    summary = {"count": len(ratings), "average": sum(ratings) / len(ratings)}
    assert worker.apply_review(worker.connect, event(property_id, 5), lambda *_: summary, group)
    assert state(property_id, group) == ((Decimal("3.00"), 2000), 1)


@pytest.mark.parametrize("raw", [b"not json", {"invalid": "envelope"}])
def test_invalid_event_goes_to_dlq_without_changing_property(property_row, raw):
    dead_letters = []
    proc = processor(property_row, lambda *_: pytest.fail("must validate first"), dead_letters)
    assert proc.process(Message(raw)) == Outcome.DLQ
    assert dead_letters[0][0] == "review.created.dlq"
    assert state(*property_row) == ((Decimal("0.00"), 0), 0)


def test_missing_property_rolls_back_marker_and_dead_letters(property_row):
    dead_letters = []
    proc = processor(property_row, lambda *_: pytest.fail("must find property first"), dead_letters)
    assert proc.process(Message(event("property-" + uuid4().hex))) == Outcome.DLQ
    assert dead_letters[0][1]["payload"]["failure_class"] == "PERMANENT"
    assert state(*property_row) == ((Decimal("0.00"), 0), 0)


def test_invalid_rating_payload_is_rejected_before_summary_read(property_row):
    dead_letters = []
    created = event(property_row[0])
    created["payload"]["rating"] = 6
    proc = processor(property_row, lambda *_: pytest.fail("must validate first"), dead_letters)
    assert proc.process(Message(created)) == Outcome.DLQ
    assert "PAYLOAD_INVALID" in dead_letters[0][1]["payload"]["failure_reason"]
    assert state(*property_row) == ((Decimal("0.00"), 0), 0)


def test_http_summary_is_unfiltered_public_and_forwards_trace():
    def respond(request):
        assert request.method == "POST" and request.url == "http://reviews/reviews/byProperty"
        assert json.loads(request.content) == {"property_id": "property-test", "page": 1, "page_size": 1}
        assert request.headers["X-Trace-Id"] == "trace-test"
        assert "authorization" not in request.headers
        assert request.extensions["timeout"]["read"] <= 3
        return httpx.Response(200, json={"data": [{"rating": 1}], "summary": {"count": 2000, "average": 3}})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        reader = worker.HTTPSummaryReader("http://reviews/", client=client)
        assert reader("property-test", "trace-test") == {"count": 2000, "average": 3}


@pytest.mark.parametrize("body", [{}, {"summary": None}, {"summary": {"count": 1, "average": 9}},
                                  {"summary": {"count": True, "average": 1}},
                                  {"summary": {"count": 0, "average": 0}}])
def test_malformed_summary_is_retryable(body):
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=body))) as client:
        with pytest.raises(TransientError):
            worker.HTTPSummaryReader("http://reviews", client=client)("property-test", "trace-test")


def test_http_failure_is_retryable():
    def timeout(_):
        raise httpx.ReadTimeout("timeout")

    with httpx.Client(transport=httpx.MockTransport(timeout)) as client:
        with pytest.raises(TransientError):
            worker.HTTPSummaryReader("http://reviews", client=client)("property-test", "trace-test")


@pytest.mark.parametrize("status", [404, 503])
def test_http_error_response_is_retryable(status):
    with httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(status))) as client:
        with pytest.raises(TransientError):
            worker.HTTPSummaryReader("http://reviews", client=client)("property-test", "trace-test")
