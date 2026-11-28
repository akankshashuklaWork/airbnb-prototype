"""Redis cache-aside for search with namespace-version invalidation (US-15, ADR-006, architecture.md 8).

    key = search:{city}:{ns}:{sha1(filters)}     ns = GET search:ns:{city}   (searches without a city use "global")

A listing or availability change, AFTER its MySQL commit, runs INCR on search:ns:{city} and search:ns:global. Every
older key for that city becomes unreachable at once, in O(1). A reader that read the namespace before the change and
stores its (old) result afterwards stores it under the OLD namespace, which nobody reads any more: no stale reads
after the write has returned.

Redis is optional. Every call has a short timeout; any error opens a breaker and search goes straight to MySQL
(meta.cache = "BYPASS"). If an invalidation fails, this process skips the cache for a full TTL: by then every entry
written before the failure has expired, so nothing stale can be served when Redis comes back.
"""
from __future__ import annotations

import hashlib
import json
import logging
import time
import unicodedata
from collections.abc import Callable
from typing import Any, Protocol

log = logging.getLogger("property-service.cache")

GLOBAL = "global"


class RedisLike(Protocol):  # the few redis-py calls used here
    def get(self, key: str) -> Any: ...
    def setex(self, key: str, seconds: int, value: str) -> Any: ...
    def incr(self, key: str) -> Any: ...


def city_slot(city: str | None) -> str:
    """Same slot for every spelling MySQL treats as the same city (the column's collation ignores case and accents)."""
    if city is None:
        return GLOBAL
    plain = "".join(ch for ch in unicodedata.normalize("NFKD", city) if not unicodedata.combining(ch))
    return "city:" + plain.casefold()


class SearchCache:
    def __init__(self, client: RedisLike | None, *, ttl: int = 60, cooldown: float = 5.0,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._redis = client
        self.ttl = ttl
        self.cooldown = cooldown
        self._clock = clock
        self._skip_until = 0.0

    # ---------------------------------------------------------------- reads
    def key_for(self, city: str | None, filters: dict[str, Any]) -> str | None:
        """Read the namespace FIRST (before MySQL). None means: do not use the cache for this request."""
        slot = city_slot(city)
        ns = self._call(lambda r: r.get(f"search:ns:{slot}"))
        if ns is _FAILED:
            return None
        digest = hashlib.sha1(json.dumps(filters, sort_keys=True, default=str).encode()).hexdigest()
        return f"search:{slot}:{int(ns or 0)}:{digest}"

    def get(self, key: str) -> Any | None:
        raw = self._call(lambda r: r.get(key))
        return None if raw is _FAILED or raw is None else json.loads(raw)

    def put(self, key: str, value: Any) -> None:
        raw = json.dumps(value)  # outside _call: a bug here must fail loudly, not look like "Redis is down"
        self._call(lambda r: r.setex(key, self.ttl, raw))

    # ---------------------------------------------------------------- writes
    def invalidate(self, *cities: str | None) -> bool:
        """Call after the MySQL commit. Bumps each city's namespace and the global one. False if Redis failed."""
        if self._redis is None:
            return True  # no cache configured: nothing can be stale
        slots = {city_slot(c) for c in cities if c is not None} | {GLOBAL}
        ok = True
        for slot in sorted(slots):
            if self._call(lambda r, s=slot: r.incr(f"search:ns:{s}"), always=True) is _FAILED:
                ok = False
        if not ok:
            self._skip_until = max(self._skip_until, self._clock() + self.ttl)
            log.warning("cache invalidation failed for %s; search bypasses the cache for %ss", sorted(slots), self.ttl)
        return ok

    # -------------------------------------------------------------- helpers
    def available(self) -> bool:
        return self._redis is not None and self._clock() >= self._skip_until

    def _call(self, fn: Callable[[RedisLike], Any], *, always: bool = False) -> Any:
        """always=True: try even while the breaker is open (an invalidation must never be skipped silently)."""
        if self._redis is None or (not always and not self.available()):
            return _FAILED
        try:
            return fn(self._redis)
        except Exception as exc:  # timeout, connection refused, bad reply: all mean "no cache right now"
            self._skip_until = max(self._skip_until, self._clock() + self.cooldown)
            log.warning("redis unavailable (%s: %s); bypassing the cache for %ss", type(exc).__name__, exc, self.cooldown)
            return _FAILED


_FAILED = object()


def connect_redis(url: str | None, timeout: float) -> RedisLike | None:
    if not url:
        return None
    try:
        import redis  # lazy: importing the service needs no Redis library
        from redis.backoff import NoBackoff
        from redis.retry import Retry
    except ImportError:
        # `app.main` builds the app when it is imported, so a missing library must not crash the service (or every test
        # import): run without a cache, as if REDIS_URL were empty, and say so. `make venv` installs it.
        log.warning("the redis library is not installed (run `make venv`); search runs without the cache")
        return None

    # No retries: redis-py's default retry with backoff turned one refused connection into a 4.3 s wait (measured).
    # The breaker above is the retry policy; a search must never wait for Redis longer than the timeout.
    return redis.Redis.from_url(url, socket_timeout=timeout, socket_connect_timeout=timeout, decode_responses=True,
                                retry=Retry(NoBackoff(), 0))
