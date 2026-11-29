"""The realtime-gateway on port 8008: message.new, booking.status and availability.changed (api-specification 9.1)."""

import asyncio
import json
import os
import re
import threading
import time
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass

import jwt
from api_contract import create_app
from fastapi import WebSocket, WebSocketDisconnect

from .consumer import consume
from .hub import Connection, Hub
from .presence import Presence, RedisPresence


@dataclass(frozen=True)
class Settings:
    jwt_secret: str = "change-me-dev-only"
    kafka_bootstrap: str = "127.0.0.1:9092"
    redis_url: str = "redis://localhost:6380/0"
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @classmethod
    def from_env(cls):
        defaults = cls()
        return cls(**{name: os.getenv(name.upper(), getattr(defaults, name)) for name in cls.__dataclass_fields__})


PROPERTY_CHANNEL = re.compile(r"^property:[A-Za-z0-9_.:-]{1,128}$")
MAX_PROPERTY_CHANNELS = 20  # per connection: one page watches a few listings, not the catalogue


def watching(connection):
    return sum(channel.startswith("property:") for channel in connection.channels)


def change_subscription(connection, action, channel):
    """Own `user:` channel, or any `property:` channel (availability is public data). Returns a problem or None."""
    own = isinstance(channel, str) and channel == "user:" + connection.user
    shared = isinstance(channel, str) and PROPERTY_CHANNEL.fullmatch(channel) is not None
    if not (own or shared):
        return "Only your own channel and property channels are available"
    if action == "unsubscribe":
        connection.channels.discard(channel)
    elif shared and channel not in connection.channels and watching(connection) >= MAX_PROPERTY_CHANNELS:
        return f"At most {MAX_PROPERTY_CHANNELS} property channels per connection"
    else:
        connection.channels.add(channel)
    return None


def create_gateway_app(*, settings=None, start_consumer=True, presence_store=None):
    settings, hub = settings or Settings.from_env(), Hub()
    presence = Presence(hub, presence_store or RedisPresence(settings.redis_url))
    allowed_origins = {value.strip() for value in settings.allowed_origins.split(",")}

    @asynccontextmanager
    async def lifespan(app):
        stop = threading.Event()
        task = None
        if start_consumer:
            task = asyncio.create_task(asyncio.to_thread(consume, settings, hub, asyncio.get_running_loop(), stop))
        else:
            hub.ready = True
        presence_task = asyncio.create_task(presence.run())
        try:
            yield
        finally:
            stop.set()
            presence_task.cancel()
            with suppress(asyncio.CancelledError):
                await presence_task
            await hub.unavailable()
            if task:
                await task
            await presence.store.close()

    def ready():
        if not hub.ready:
            raise RuntimeError("Kafka fan-out is not ready")

    app = create_app("realtime-gateway", lifespan=lifespan, readiness_checks={"message_stream": ready})
    app.state.hub = hub
    app.state.presence = presence

    @app.websocket("/ws")
    async def websocket(socket: WebSocket, token: str = ""):
        # Uvicorn logs the scope on accept/close. Remove the query after FastAPI extracts the bearer token.
        socket.scope["query_string"] = b""
        await socket.accept()
        origin = socket.headers.get("origin")
        if origin and origin not in allowed_origins:
            return await socket.close(code=4403)
        try:
            claims = jwt.decode(
                token, settings.jwt_secret, algorithms=["HS256"], options={"require": ["sub", "role", "exp"]}
            )
            if claims["role"] not in ("guest", "host") or not claims["sub"].startswith(claims["role"] + "-"):
                raise ValueError("Invalid account")
            remaining = float(claims["exp"]) - time.time()
        except (jwt.PyJWTError, TypeError, ValueError, AttributeError):
            return await socket.close(code=4401)
        if not hub.ready:
            return await socket.close(code=1013)
        connection = Connection(claims["sub"])
        hub.connections.add(connection)

        async def receive():
            while True:
                try:
                    frame = await socket.receive_json()
                except (json.JSONDecodeError, UnicodeDecodeError, KeyError):
                    frame = None
                if not isinstance(frame, dict):
                    await connection.queue.put({"type": "error", "message": "Send a JSON action"})
                elif frame.get("action") == "ping":
                    await connection.queue.put({"type": "pong"})
                elif frame.get("action") in ("subscribe", "unsubscribe"):
                    problem = change_subscription(connection, frame["action"], frame.get("channel"))
                    if problem:
                        await connection.queue.put({"type": "error", "message": problem})
                    else:
                        await presence.handle(connection, frame)
                elif await presence.handle(connection, frame):
                    pass
                else:
                    await connection.queue.put({"type": "error", "message": "Send a subscribe, unsubscribe or ping action"})

        async def send():
            while True:
                frame = await connection.queue.get()
                if frame is None:
                    await socket.close(code=1013)
                    return
                await socket.send_json(frame)

        tasks = [asyncio.create_task(receive()), asyncio.create_task(send())]
        try:
            done, _ = await asyncio.wait(tasks, timeout=max(0, remaining), return_when=asyncio.FIRST_COMPLETED)
            if not done:
                await socket.close(code=4401)
            for task in done:
                task.result()
        except WebSocketDisconnect:
            pass
        finally:
            hub.connections.discard(connection)
            for task in tasks:
                task.cancel()
                with suppress(asyncio.CancelledError, WebSocketDisconnect):
                    await task
            await presence.disconnect(connection)

    return app
