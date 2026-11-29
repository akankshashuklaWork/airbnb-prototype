"""Real Redis checks use a unique namespace and delete only their own keys."""

import asyncio
import os
import time
from uuid import uuid4

import pytest
from app.main import Settings, create_gateway_app
from app.presence import LEASE_SECONDS, REDIS_TIMEOUT_SECONDS, RedisPresence
from fastapi.testclient import TestClient
from redis import Redis
from redis.exceptions import RedisError
from test_gateway import SECRET
from test_presence import expect_count, guest_token, join


@pytest.fixture
def redis_namespace():
    url = os.getenv("PRESENCE_REDIS_URL", "redis://localhost:6380/0")
    client = Redis.from_url(url, socket_connect_timeout=0.3, socket_timeout=0.3)
    try:
        client.ping()
    except RedisError:
        client.close()
        pytest.skip("Real Redis unavailable; set PRESENCE_REDIS_URL")
    prefix = "test-presence-" + uuid4().hex + ":"
    try:
        yield url, prefix
    finally:
        keys = list(client.scan_iter(match=prefix + "*"))
        if keys:
            client.delete(*keys)
        client.close()


def test_atomic_distinct_counts_and_independent_tab_leases(redis_namespace):
    async def scenario():
        store = RedisPresence(redis_namespace[0], prefix=redis_namespace[1])
        try:
            # Forty overlapping joins for twenty guests, with independent connection members.
            await asyncio.gather(*(
                store.update("property-one", user=f"guest-{user}", connection_id=f"{user}-{tab}", action="join")
                for user in range(20) for tab in range(2)
            ))
            assert await store.update("property-one") == 20
            await asyncio.gather(*(
                store.update("property-one", user=f"guest-{user}", connection_id=f"{user}-0", action="leave")
                for user in range(20)
            ))
            assert await store.update("property-one") == 20
            assert await store.update("property-two") == 0
            # A stale connection must not survive reads after its lease.
            old = await store.redis.zrange(store.prefix + "property-one", 0, 0)
            await store.redis.zadd(store.prefix + "property-one", {old[0]: 0})
            assert await store.update("property-one") == 19
            await asyncio.gather(*(
                store.update("property-one", user=f"guest-{user}", connection_id=f"{user}-1", action="leave")
                for user in range(20)
            ))
            assert await store.update("property-one") == 0
        finally:
            await store.close()
    asyncio.run(scenario())


def test_two_gateway_instances_share_distinct_counts_and_leave(redis_namespace):
    apps = [
        create_gateway_app(
            settings=Settings(jwt_secret=SECRET), start_consumer=False,
            presence_store=RedisPresence(redis_namespace[0], prefix=redis_namespace[1]),
        ) for _ in range(2)
    ]
    with TestClient(apps[0]) as one, TestClient(apps[1]) as two:
        with one.websocket_connect("/ws?token=" + guest_token()) as first:
            join(first)
            expect_count(first, 1)
            with two.websocket_connect("/ws?token=" + guest_token()) as same_guest:
                join(same_guest)
                expect_count(same_guest, 1)
                with two.websocket_connect("/ws?token=" + guest_token("two")) as other:
                    join(other)
                    expect_count(other, 2)
                    expect_count(first, 2)
                    first.send_json({"action": "presence_leave", "property_id": "property-one"})
                    expect_count(same_guest, 2)
                expect_count(same_guest, 1)
            first.send_json({"action": "subscribe", "channel": "property:property-one"})
            # First may have older queued snapshots from before it left.
            expect_count(first, 0)


def test_missing_disconnect_cleanup_expires_on_another_gateway_within_45_seconds(redis_namespace):
    store = RedisPresence(redis_namespace[0], prefix=redis_namespace[1])
    app = create_gateway_app(settings=Settings(jwt_secret=SECRET), start_consumer=False, presence_store=store)
    with TestClient(app) as client:
        async def abandoned_join():
            # Emulates a gateway dying immediately after Redis accepts its join: no leave is sent.
            await store.update("property-one", user="guest-abandoned", connection_id="abandoned", action="join")
        started = time.monotonic()
        client.portal.call(abandoned_join)
        with client.websocket_connect("/ws?token=" + guest_token()) as watcher:
            watcher.send_json({"action": "subscribe", "channel": "property:property-one"})
            expect_count(watcher, 1)
            while True:
                frame = watcher.receive_json()
                assert frame["type"] == "presence"
                if frame["data"]["count"] == 0:
                    break
                assert time.monotonic() - started < 45
            elapsed = time.monotonic() - started
            assert LEASE_SECONDS <= elapsed < 45
            print(f"Abandoned connection disappeared after {elapsed:.3f}s (40s lease, no disconnect cleanup).")


def test_redis_call_timeout_is_bounded_even_when_server_never_responds():
    async def scenario():
        writers = []

        async def stalled(reader, writer):
            writers.append(writer)
            await reader.read()

        server = await asyncio.start_server(stalled, "127.0.0.1", 0)
        store = RedisPresence(f"redis://127.0.0.1:{server.sockets[0].getsockname()[1]}/0")
        try:
            started = time.monotonic()
            with pytest.raises((TimeoutError, RedisError)):
                await store.update("property-one")
            assert time.monotonic() - started < REDIS_TIMEOUT_SECONDS + 0.2
        finally:
            await store.close()
            server.close()
            for writer in writers:
                writer.close()
                await writer.wait_closed()
            await server.wait_closed()
    asyncio.run(scenario())
