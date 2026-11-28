"""US-15 search cache rules with the in-memory repository and a stand-in Redis (no Docker needed).
The same flows against real MySQL + real Redis are in tests/integration/test_search_cache.py (run by CI).
"""
import sys
import time

import jwt
import pytest
from app.cache import SearchCache, city_slot, connect_redis
from app.config import Settings
from app.main import create_property_app
from app.repository.memory import InMemoryPropertyRepository
from fastapi.testclient import TestClient

SETTINGS = Settings(jwt_secret="test-secret-that-is-at-least-32-bytes-long")
HOST = "host-aaa"


class FakeRedis:
    def __init__(self):
        self.data, self.down, self.calls = {}, False, 0

    def _check(self):
        self.calls += 1
        if self.down:
            raise ConnectionError("redis stopped")

    def get(self, key):
        self._check()
        return self.data.get(key)

    def setex(self, key, seconds, value):
        self._check()
        self.data[key] = value

    def incr(self, key):
        self._check()
        self.data[key] = str(int(self.data.get(key, 0)) + 1)
        return int(self.data[key])


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def token(sub, role="host"):
    now = int(time.time())
    raw = jwt.encode({"sub": sub, "role": role, "iat": now, "exp": now + 600}, SETTINGS.jwt_secret, algorithm="HS256")
    return {"Authorization": f"Bearer {raw}"}


@pytest.fixture
def env():
    redis, clock = FakeRedis(), Clock()
    cache = SearchCache(redis, ttl=60, cooldown=5, clock=clock)
    client = TestClient(create_property_app(InMemoryPropertyRepository(), SETTINGS, cache))
    return client, redis, clock


def create(client, city="San Jose", price=100):
    body = {"title": "Loft", "description": "d", "property_type": "LOFT", "address_line": "1 Main St", "city": city,
            "state": "CA", "capacity": 2, "bedrooms": 1, "bathrooms": 1, "nightly_price": price, "status": "ACTIVE"}
    r = client.post("/properties/create", json=body, headers=token(HOST))
    assert r.status_code == 201, r.text
    return r.json()["data"]


def search(client, **body):
    r = client.post("/properties/search", json=body)
    assert r.status_code == 200, r.text
    j = r.json()
    assert r.headers["X-Cache"] == j["meta"]["cache"]
    return j["meta"]["cache"], [(x["property_id"], x["nightly_price"]) for x in j["data"]], j


def update_price(client, pid, price):
    r = client.post("/properties/update", json={"property_id": pid, "nightly_price": price}, headers=token(HOST))
    assert r.status_code == 200, r.text


def test_first_search_misses_then_identical_search_hits_with_the_same_body(env):
    client, _, _ = env
    create(client)
    first, second = search(client, city="San Jose"), search(client, city="San Jose")
    assert (first[0], second[0]) == ("MISS", "HIT")
    def body(j):
        return {k: v for k, v in j.items() if k not in ("meta", "trace_id")}

    assert body(first[2]) == body(second[2]) and first[1]
    assert second[2]["meta"]["strategy"] == "cached"
    assert search(client, city="San Jose", sort="price_asc")[0] == "MISS"  # different filters, different key


def test_price_update_makes_the_next_search_miss_and_show_the_new_price(env):
    client, _, _ = env
    pid = create(client)["property_id"]
    search(client, city="San Jose")
    update_price(client, pid, 250)
    assert search(client, city="San Jose")[:2] == ("MISS", [(pid, 250.0)])
    assert search(client)[0] == "MISS"  # searches without a city use the global namespace, bumped too


def test_create_delete_and_availability_changes_invalidate(env):
    client, _, _ = env
    pid = create(client)["property_id"]
    search(client, city="San Jose")
    create(client, price=90)
    assert search(client, city="San Jose")[0] == "MISS"
    r = client.post("/properties/availability", headers=token(HOST),
                    json={"property_id": pid, "action": "BLOCK", "start_date": "2030-01-10", "end_date": "2030-01-12"})
    assert r.status_code == 201, r.text
    assert search(client, city="San Jose")[0] == "MISS"
    assert client.post("/properties/delete", json={"property_id": pid}, headers=token(HOST)).status_code == 200
    cache, rows, _ = search(client, city="San Jose")
    assert cache == "MISS" and pid not in [p for p, _ in rows]


def test_a_booking_reserve_and_release_invalidate_dated_searches(env):
    """The booking worker holds nights with RESERVE and frees them with RELEASE. A dated search must follow at once:
    a listing whose nights were just taken must not be offered from the cache."""
    client, _, _ = env
    pid = create(client)["property_id"]
    dates = {"city": "San Jose", "check_in": "2030-03-10", "check_out": "2030-03-13"}
    assert search(client, **dates)[0] == "MISS"
    cache, rows, _ = search(client, **dates)
    assert cache == "HIT" and pid in [p for p, _ in rows]  # warm: the listing is offered for those dates

    service = token("booking-service", "service")
    held = client.post("/properties/availability", headers=service, json={
        "property_id": pid, "action": "RESERVE", "start_date": "2030-03-10", "end_date": "2030-03-13",
        "reservation_id": "res-cache-1"})
    assert held.status_code < 300, held.text
    cache, rows, _ = search(client, **dates)
    assert cache == "MISS" and pid not in [p for p, _ in rows]  # taken: gone from the very next search

    freed = client.post("/properties/availability", headers=service, json={
        "property_id": pid, "action": "RELEASE", "reservation_id": "res-cache-1"})
    assert freed.status_code < 300, freed.text
    cache, rows, _ = search(client, **dates)
    assert cache == "MISS" and pid in [p for p, _ in rows]  # released: offered again


def test_a_change_in_one_city_keeps_the_other_citys_cache(env):
    client, _, _ = env
    sj = create(client)["property_id"]
    create(client, city="Austin")
    search(client, city="San Jose"), search(client, city="Austin")
    update_price(client, sj, 120)
    assert search(client, city="Austin")[0] == "HIT" and search(client, city="San Jose")[0] == "MISS"


def test_moving_a_listing_to_another_city_invalidates_both(env):
    client, _, _ = env
    pid = create(client)["property_id"]
    search(client, city="San Jose"), search(client, city="Austin")
    r = client.post("/properties/update", json={"property_id": pid, "city": "Austin"}, headers=token(HOST))
    assert r.status_code == 200, r.text
    assert search(client, city="San Jose")[:2] == ("MISS", [])
    assert search(client, city="Austin")[:2] == ("MISS", [(pid, 100.0)])


def test_city_spellings_mysql_treats_as_equal_share_one_namespace():
    assert city_slot("San José") == city_slot("san jose") == city_slot("SAN JOSE")
    assert city_slot("San Jose") != city_slot("Austin") and city_slot(None) == "global"


def test_a_hosts_own_listings_view_never_uses_the_cache(env):
    client, redis, _ = env
    create(client)
    r = client.post("/properties/search", json={"host_id": HOST}, headers=token(HOST))
    before = redis.calls
    r = client.post("/properties/search", json={"host_id": HOST}, headers=token(HOST))
    assert r.json()["meta"]["cache"] == "BYPASS" and redis.calls == before


def test_redis_down_gives_bypass_with_correct_results_then_caching_resumes(env):
    client, redis, clock = env
    pid = create(client)["property_id"]
    search(client, city="San Jose")
    redis.down = True
    assert search(client, city="San Jose")[:2] == ("BYPASS", [(pid, 100.0)])
    calls = redis.calls
    assert search(client, city="San Jose")[0] == "BYPASS" and redis.calls == calls  # breaker open: no 50 ms wait
    redis.down, clock.now = False, clock.now + 6  # Redis back, cooldown over
    assert search(client, city="San Jose")[0] == "HIT"


def test_a_failed_invalidation_bypasses_the_cache_for_a_full_ttl(env):
    """Redis blips during a price change: entries from before the change may still be in Redis when it comes back."""
    client, redis, clock = env
    pid = create(client)["property_id"]
    search(client, city="San Jose")
    redis.down = True
    update_price(client, pid, 300)  # the write itself still succeeds
    redis.down = False
    clock.now += 30  # past the 5 s cooldown, still inside the 60 s TTL
    assert search(client, city="San Jose")[:2] == ("BYPASS", [(pid, 300.0)])
    clock.now += 31
    assert search(client, city="San Jose")[0] in ("MISS", "HIT")


def test_a_missing_redis_library_means_no_cache_not_a_crash(monkeypatch):
    """`app.main` builds the app on import: a machine that has not run `make venv` since this PR must still start."""
    monkeypatch.setitem(sys.modules, "redis", None)  # makes `import redis` fail
    assert connect_redis("redis://127.0.0.1:6380/0", 0.05) is None


def test_no_redis_configured_means_bypass_and_writes_still_work():
    client = TestClient(create_property_app(InMemoryPropertyRepository(), SETTINGS))
    pid = create(client)["property_id"]
    update_price(client, pid, 110)
    assert search(client, city="San Jose")[:2] == ("BYPASS", [(pid, 110.0)])


def test_saved_flags_are_per_guest_and_never_stored_in_the_cache(env):
    client, redis, _ = env
    pid = create(client)["property_id"]
    assert client.post("/properties/save", json={"property_id": pid}, headers=token("guest-a", "guest")).status_code == 200

    def flags(guest):
        r = client.post("/properties/search", json={"city": "San Jose"}, headers=token(guest, "guest"))
        return r.json()["meta"]["cache"], [row["saved"] for row in r.json()["data"]]

    assert flags("guest-a") == ("MISS", [True])
    assert flags("guest-b") == ("HIT", [False])  # same cached page, this guest's own flag
    assert flags("guest-a") == ("HIT", [True])
    assert all('"saved"' not in v for k, v in redis.data.items() if not k.startswith("search:ns:"))
    assert "saved" not in search(client, city="San Jose")[2]["data"][0]  # anonymous: no flag at all
