"""US-15 / REQ-CACHE-01..03 against REAL MySQL (property_db) and REAL Redis, the way CI's integration job runs them.

    make up && .venv/bin/python -m pytest tests/integration/test_search_cache.py -v

Skipped when MySQL or Redis is not reachable.
"""
from __future__ import annotations

import sys
import threading
import time
import uuid
from pathlib import Path

import pytest

redis = pytest.importorskip("redis")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "services" / "property-service"))

from app.cache import SearchCache, connect_redis  # noqa: E402
from app.config import load_settings  # noqa: E402
from app.domain.security import Claims  # noqa: E402
from app.main import create_property_app  # noqa: E402
from app.models.property import PropertyCreate, PropertyUpdate  # noqa: E402
from app.models.search import SearchRequest  # noqa: E402
from app.repository.base import RepositoryUnavailable  # noqa: E402
from app.repository.mysql import MySQLPropertyRepository  # noqa: E402

SETTINGS = load_settings()
HOST = Claims(sub="host-cache-test", role="host")


class Switchable:
    """A real Redis client that the test can 'stop' (point at a port where nothing listens) and 'restart'."""

    def __init__(self):
        self.up = connect_redis(SETTINGS.redis_url, SETTINGS.redis_timeout)  # exactly what the service uses
        self.down = connect_redis("redis://127.0.0.1:1/0", SETTINGS.redis_timeout)
        self.current = self.up

    def __getattr__(self, name):
        return getattr(self.current, name)


def make_stack(ttl=60, cooldown=5.0):
    repo = MySQLPropertyRepository(SETTINGS)
    try:
        repo.ping()
    except RepositoryUnavailable as exc:
        pytest.skip(f"MySQL not reachable: {exc}")
    client = Switchable()
    try:
        client.up.ping()
    except redis.RedisError as exc:
        pytest.skip(f"Redis not reachable at {SETTINGS.redis_url}: {exc}")
    app = create_property_app(repo, SETTINGS, SearchCache(client, ttl=ttl, cooldown=cooldown))
    return app.state.service, client


@pytest.fixture
def stack():
    return make_stack()


def new_listing(service, price=100):
    city = f"Cache City {uuid.uuid4().hex[:8]}"
    data = PropertyCreate(title="Cache test", description="d", property_type="LOFT", address_line="1 Main St", city=city,
                          state="CA", capacity=2, bedrooms=1, bathrooms=1, nightly_price=price, status="ACTIVE")
    return service.create(HOST, data, "trace-cache-test-0001")["property_id"], city


def find(service, city):
    rows, _, meta = service.search(None, SearchRequest(city=city))
    return meta["cache"], [r["nightly_price"] for r in rows]


def set_price(service, pid, price):
    service.update(HOST, PropertyUpdate(property_id=pid, nightly_price=price), "trace-cache-test-0002")


def test_miss_then_hit_then_price_update_misses_with_the_new_price(stack):
    service, _ = stack
    pid, city = new_listing(service)
    assert [find(service, city) for _ in range(2)] == [("MISS", [100.0]), ("HIT", [100.0])]
    set_price(service, pid, 175)
    assert find(service, city) == ("MISS", [175.0])
    assert find(service, city) == ("HIT", [175.0])


def test_100_update_read_races_give_zero_stale_reads_after_the_update_returned(stack):
    """Readers keep searching (and re-filling the cache) while the price goes 101, 102, ... 200. A read that STARTED
    after an update returned must show that price or a newer one. Prices only go up, so 'older' is easy to spot."""
    service, _ = stack
    pid, city = new_listing(service, price=100)
    returned: list[tuple[float, float]] = []  # (time the update returned, price)
    reads: list[tuple[float, str, float]] = []  # (time the read started, cache, price seen)
    stop, lock = threading.Event(), threading.Lock()

    def reader():
        while not stop.is_set():
            started = time.monotonic()
            cache, prices = find(service, city)
            with lock:
                reads.append((started, cache, prices[0]))

    threads = [threading.Thread(target=reader) for _ in range(8)]
    for t in threads:
        t.start()
    for price in range(101, 201):
        set_price(service, pid, price)
        returned.append((time.monotonic(), float(price)))
    stop.set()
    for t in threads:
        t.join(10)

    stale = []
    for started, cache, seen in reads:
        done_before = [p for at, p in returned if at < started]
        if done_before and seen < done_before[-1]:
            stale.append((cache, seen, done_before[-1]))
    hits = sum(1 for _, cache, _ in reads if cache == "HIT")
    print(f"\n{len(reads)} reads during 100 updates: {hits} HIT, {len(reads) - hits} MISS, {len(stale)} stale")
    assert stale == [], stale[:5]
    assert hits > 0  # the cache really was in use while racing, so the check means something


def test_redis_down_searches_still_work_as_bypass_then_caching_resumes():
    """Real time, short TTL (2 s) so the test can wait for Redis's own expiry instead of pretending."""
    service, client = make_stack(ttl=2, cooldown=0.5)
    pid, city = new_listing(service)
    assert find(service, city) == ("MISS", [100.0])  # now cached in Redis for 2 s
    client.current = client.down  # "stop" Redis
    started = time.perf_counter()
    results = [find(service, city) for _ in range(20)]
    took = (time.perf_counter() - started) * 1000
    assert results == [("BYPASS", [100.0])] * 20
    assert took / 20 < 250, f"{took / 20:.0f} ms per search with Redis down"  # MySQL time plus at most a 50 ms timeout
    set_price(service, pid, 130)  # writes keep working; this invalidation fails
    print(f"\n20 searches with Redis down: {took:.0f} ms in total, {took / 20:.0f} ms each")
    client.current = client.up  # "restart" Redis: the 100 entry is still in it
    time.sleep(0.6)  # breaker cooldown over, entry not yet expired
    assert find(service, city) == ("BYPASS", [130.0])  # never the old 100 from before the outage
    time.sleep(2)  # every entry written before the failed invalidation has now expired
    assert find(service, city) == ("MISS", [130.0])
    assert find(service, city) == ("HIT", [130.0])
