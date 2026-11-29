"""US-15 part 2: the property-cache-invalidator worker, against REAL Redis (and real MySQL for the end-to-end case).
Kafka messages are stood in for by FakeMessage; test_invalidator_with_real_kafka does the broker round trip
(RUN_INTEGRATION=1 with the compose stack, as CI's integration job runs it).

    make up && .venv/bin/python -m pytest tests/integration/test_cache_invalidator.py -v
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
import uuid
from pathlib import Path

import pytest

redis = pytest.importorskip("redis")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services" / "property-service"))

from event_contracts import make_envelope, validate_envelope  # noqa: E402
from platform_kit import Outcome, StepLogger  # noqa: E402

_spec = importlib.util.spec_from_file_location("cache_invalidator", ROOT / "workers" / "property-worker" / "cache_invalidator.py")
worker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(worker)

REDIS_URL = os.environ.get("REDIS_URL", "redis://127.0.0.1:6380/0")
QUIET = StepLogger("test", sink=lambda record: None)


class FakeMessage:
    def __init__(self, envelope, topic):
        self._value, self._topic = json.dumps(envelope).encode(), topic

    def topic(self): return self._topic
    def partition(self): return 0
    def offset(self): return 0
    def key(self): return None
    def error(self): return None
    def value(self): return self._value


class Dlq:
    def __init__(self):
        self.records = []

    def __call__(self, topic, envelope):
        validate_envelope(envelope, topic)
        self.records.append((topic, envelope))


@pytest.fixture
def cache():
    client = worker.search_cache.connect_redis(REDIS_URL, 0.5)
    try:
        client.ping()
    except redis.RedisError as exc:
        pytest.skip(f"Redis not reachable at {REDIS_URL}: {exc}")
    return worker.search_cache.SearchCache(client)


def updated(city, old_city=None, version=2):
    pid = f"property-{uuid.uuid4()}"
    payload = {"property_id": pid, "host_id": "host-x", "city": city, "changed_fields": ["nightly_price"],
               "row_version": version, "new": {"nightly_price": 130.0}}
    if old_city:
        payload |= {"changed_fields": ["city"], "old": {"city": old_city}, "new": {"city": city}}
    return make_envelope("property.updated", "property", pid, payload, actor_id="host-x",
                         idempotency_key=f"property.updated-{pid}-v{version}")


def availability(city):
    pid = f"property-{uuid.uuid4()}"
    payload = {"property_id": pid, "city": city, "action": "BLOCK", "start_date": "2030-01-10",
               "end_date": "2030-01-12", "availability_version": 1, "source": "HOST"}
    return make_envelope("availability.updated", "availability", pid, payload, actor_id="host-x",
                         idempotency_key=f"availability.updated-{pid}-v1")


def processor(cache, dlq=None):
    return worker.build_processor(cache, dlq or Dlq(), group=f"cache-invalidator-test-{uuid.uuid4()}",
                                  step_logger=QUIET, sleep=lambda s: None)


def keys(cache, *cities):
    return [cache.key_for(c, {"sort": "rating_desc"}) for c in cities]


def test_property_updated_makes_that_citys_old_entries_unreachable_and_keeps_other_cities(cache):
    a, b = f"Inval A {uuid.uuid4().hex[:6]}", f"Inval B {uuid.uuid4().hex[:6]}"
    before = keys(cache, a, b, None)
    assert processor(cache).process(FakeMessage(updated(a), "property.updated")) == Outcome.PROCESSED
    after = keys(cache, a, b, None)
    assert after[0] != before[0] and after[1] == before[1] and after[2] != before[2]  # city A + global bumped, B kept


def test_a_listing_moved_to_another_city_invalidates_both(cache):
    old, new = f"Old {uuid.uuid4().hex[:6]}", f"New {uuid.uuid4().hex[:6]}"
    before = keys(cache, old, new)
    processor(cache).process(FakeMessage(updated(new, old_city=old), "property.updated"))
    assert all(x != y for x, y in zip(keys(cache, old, new), before, strict=True))


def test_availability_updated_invalidates_the_city(cache):
    city = f"Avail {uuid.uuid4().hex[:6]}"
    before = keys(cache, city)
    assert processor(cache).process(FakeMessage(availability(city), "availability.updated")) == Outcome.PROCESSED
    assert keys(cache, city) != before


def test_a_duplicate_delivery_is_harmless(cache):
    city, proc = f"Dup {uuid.uuid4().hex[:6]}", processor(cache)
    ev = updated(city)
    outcomes = [proc.process(FakeMessage(ev, "property.updated")) for _ in range(2)]
    assert outcomes == [Outcome.PROCESSED, Outcome.DUPLICATE_SKIPPED]


def test_redis_down_retries_then_dead_letters_instead_of_dropping_the_event():
    down = worker.search_cache.SearchCache(worker.search_cache.connect_redis("redis://127.0.0.1:1/0", 0.05))
    dlq = Dlq()
    assert processor(down, dlq).process(FakeMessage(updated("Anywhere"), "property.updated")) == Outcome.DLQ
    assert [t for t, _ in dlq.records] == ["property.updated.dlq"]
    payload = dlq.records[0][1]["payload"]
    assert payload["failure_class"] == "TRANSIENT_EXHAUSTED" and payload["attempts"] == 3


def test_safety_net_fixes_a_cache_that_missed_its_invalidation(cache):
    """End to end with real MySQL: instance A changes a price while ITS Redis link is down, so its own INCR is lost.
    Instance B (another process, healthy Redis) keeps serving the old price from the cache. The worker then handles
    the property.updated event that A wrote to the outbox, and B's next search shows the new price."""
    pymysql = pytest.importorskip("pymysql")
    from app.cache import SearchCache
    from app.config import load_settings
    from app.domain.security import Claims
    from app.main import create_property_app
    from app.models.property import PropertyCreate, PropertyUpdate
    from app.models.search import SearchRequest
    from app.repository.base import RepositoryUnavailable
    from app.repository.mysql import MySQLPropertyRepository

    settings, host = load_settings(), Claims(sub="host-inval-test", role="host")
    repo = MySQLPropertyRepository(settings)
    try:
        repo.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable: {exc}")
    dead = worker.search_cache.connect_redis("redis://127.0.0.1:1/0", 0.05)
    a = create_property_app(repo, settings, SearchCache(cache._redis)).state.service
    b = create_property_app(repo, settings, SearchCache(cache._redis)).state.service
    city = f"Net City {uuid.uuid4().hex[:6]}"
    pid = a.create(host, PropertyCreate(title="Net", description="d", property_type="LOFT", address_line="1 Main St",
                                        city=city, state="CA", capacity=2, bedrooms=1, bathrooms=1, nightly_price=100,
                                        status="ACTIVE"), "trace-inval-test-0001")["property_id"]

    def b_sees():
        rows, _, meta = b.search(None, SearchRequest(city=city))
        return meta["cache"], [r["nightly_price"] for r in rows]

    assert [b_sees(), b_sees()] == [("MISS", [100.0]), ("HIT", [100.0])]
    a.cache._redis = dead  # A loses Redis just for this write
    a.update(host, PropertyUpdate(property_id=pid, nightly_price=130), "trace-inval-test-0002")
    assert b_sees() == ("HIT", [100.0])  # the gap this worker exists for

    conn = pymysql.connect(host=settings.mysql_host, port=settings.mysql_port, user=settings.mysql_user,
                           password=settings.mysql_password, database="property_db")
    with conn.cursor() as cur:  # the event the outbox relay would publish
        cur.execute("SELECT envelope FROM outbox_events WHERE topic = 'property.updated' AND msg_key = %s"
                    " ORDER BY id DESC LIMIT 1", (pid,))
        envelope = json.loads(cur.fetchone()[0])
    conn.close()
    assert envelope["payload"]["new"]["nightly_price"] == 130.0
    assert processor(cache).process(FakeMessage(envelope, "property.updated")) == Outcome.PROCESSED
    assert [b_sees(), b_sees()] == [("MISS", [130.0]), ("HIT", [130.0])]


@pytest.mark.integration
@pytest.mark.skipif(os.environ.get("RUN_INTEGRATION") != "1", reason="set RUN_INTEGRATION=1 with the compose stack running")
def test_invalidator_with_real_kafka(cache):
    from platform_kit import ConsumerRunner, ValidatingProducer

    bootstrap = os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092")
    city, dlq, group = f"Kafka City {uuid.uuid4().hex[:6]}", Dlq(), f"cache-invalidator-test-{uuid.uuid4()}"
    proc = worker.build_processor(cache, dlq, group=group, step_logger=QUIET)
    runner = ConsumerRunner(bootstrap, group, worker.TOPICS, proc, auto_offset_reset="latest")
    runner.wait_for_assignment()
    before = keys(cache, city)
    ev = updated(city)
    ValidatingProducer(bootstrap, "test").publish("property.updated", ev, key=ev["payload"]["property_id"], flush=True)
    started = time.monotonic()
    runner.run(lambda: keys(cache, city) != before or time.monotonic() - started > 15)
    runner.close()
    assert keys(cache, city) != before and dlq.records == []
