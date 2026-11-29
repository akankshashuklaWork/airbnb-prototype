"""Expiring, distinct-guest presence shared by all gateway instances."""

import asyncio
import json
import re
import time

from redis.asyncio import Redis

LEASE_SECONDS = 40
REFRESH_SECONDS = 1
REDIS_TIMEOUT_SECONDS = 0.5
PROPERTY_ID = re.compile(r"[A-Za-z0-9_.:-]{1,128}\Z")

# Redis time makes leases independent of clock differences between gateways. A member
# identifies one connection; counting its guest separately keeps multiple tabs at one.
UPDATE = """
local now = redis.call('TIME')
local timestamp = tonumber(now[1]) + tonumber(now[2]) / 1000000
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', timestamp - tonumber(ARGV[1]))
if ARGV[2] == 'join' then
    redis.call('ZADD', KEYS[1], timestamp, ARGV[3])
elseif ARGV[2] == 'leave' then
    redis.call('ZREM', KEYS[1], ARGV[3])
end
local users = {}
local count = 0
for _, member in ipairs(redis.call('ZRANGE', KEYS[1], 0, -1)) do
    local user = cjson.decode(member)[1]
    if not users[user] then
        users[user] = true
        count = count + 1
    end
end
if count > 0 then redis.call('EXPIRE', KEYS[1], math.ceil(tonumber(ARGV[1]))) end
return count
"""


class RedisPresence:
    def __init__(self, url, *, prefix="presence:"):
        self.prefix = prefix
        self.redis = Redis.from_url(url, decode_responses=True, socket_connect_timeout=0.25, socket_timeout=0.25)

    async def update(self, property_id, *, user=None, connection_id=None, action="count"):
        member = json.dumps([user, connection_id], separators=(",", ":"))
        return int(await asyncio.wait_for(
            self.redis.eval(UPDATE, 1, self.prefix + property_id, LEASE_SECONDS, action, member),
            timeout=REDIS_TIMEOUT_SECONDS,
        ))

    async def close(self):
        await self.redis.aclose()


class Presence:
    def __init__(self, hub, store):
        self.hub, self.store = hub, store
        self.lock = asyncio.Lock()

    def broadcast(self, property_id, count):
        for connection in list(self.hub.connections):
            if connection.property_id != property_id and "property:" + property_id not in connection.channels:
                continue
            if count is None:
                if property_id in connection.presence_unavailable:
                    continue
                frame = {"type": "error", "channel": "property:" + property_id,
                         "code": "PRESENCE_UNAVAILABLE", "message": "Viewer count is temporarily unavailable"}
            else:
                frame = {"type": "presence", "channel": "property:" + property_id, "data": {"count": count}}
            if count is None:
                connection.presence_unavailable.add(property_id)
            else:
                connection.presence_unavailable.discard(property_id)
            self.hub.enqueue(connection, frame)

    async def update(self, property_id, connection=None, action="count"):
        try:
            count = await self.store.update(
                property_id, user=connection.user if connection else None,
                connection_id=connection.id if connection else None, action=action,
            )
        except Exception:
            count = None
        self.broadcast(property_id, count)

    async def leave(self, connection):
        property_id, joined = connection.property_id, connection.presence_joined
        connection.property_id = None
        connection.presence_joined = False
        connection.presence_unavailable.discard(property_id)
        if property_id and joined:
            await self.update(property_id, connection, "leave")

    async def disconnect(self, connection):
        async with self.lock:
            await self.leave(connection)

    async def handle(self, connection, frame):
        action, channel = frame.get("action"), frame.get("channel")
        if action in ("presence_join", "presence_leave"):
            property_id = frame.get("property_id")
        elif action in ("subscribe", "unsubscribe") and isinstance(channel, str) and channel.startswith("property:"):
            property_id = channel.removeprefix("property:")
        else:
            return False
        if not isinstance(property_id, str) or not PROPERTY_ID.fullmatch(property_id):
            self.hub.enqueue(connection, {"type": "error", "code": "INVALID_PROPERTY", "message": "Invalid property ID"})
            return True
        if action == "presence_join" and not connection.user.startswith("guest-"):
            self.hub.enqueue(connection, {"type": "error", "channel": "property:" + property_id,
                                         "code": "PRESENCE_FORBIDDEN", "message": "Only guests can join viewer presence"})
            return True
        async with self.lock:
            if action in ("presence_leave", "unsubscribe"):
                if connection.property_id == property_id:
                    await self.leave(connection)
            elif action == "subscribe":
                await self.update(property_id)
            else:
                if connection.property_id != property_id:
                    await self.leave(connection)
                    connection.property_id = property_id
                connection.presence_joined = True
                await self.update(property_id, connection, "join")
        return True

    async def run(self):
        while True:
            started = time.monotonic()
            async with self.lock:
                properties = {channel.removeprefix("property:") for connection in self.hub.connections
                              for channel in connection.channels if channel.startswith("property:")}
                properties.update(connection.property_id for connection in self.hub.connections if connection.property_id)
                await asyncio.gather(*(self.update(property_id) for property_id in properties))
            await asyncio.sleep(max(0, REFRESH_SECONDS - (time.monotonic() - started)))
