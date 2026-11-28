"""Guest–host messaging REST API. Run uvicorn app.main:create_messaging_app --factory --port 8004."""

import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from typing import Annotated

from api_contract import ApiError, ErrorCode, create_app, get_trace_id, ok, paged
from fastapi import Depends, Request, Response
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from .directory import Directory
from .models import ByUser, ListMessages, OpenThread, SendMessage, ThreadId
from .relay import Relay
from .security import Caller, caller
from .store import MongoStore

log = logging.getLogger(__name__)
User = Annotated[Caller, Depends(caller)]


@dataclass(frozen=True)
class Settings:
    jwt_secret: str = "change-me-dev-only"
    mongo_url: str = "mongodb://127.0.0.1:27017"
    mongo_db: str = "rental_mongo"
    kafka_bootstrap: str = "127.0.0.1:9092"
    user_url: str = "http://127.0.0.1:8001"
    property_url: str = "http://127.0.0.1:8002"
    booking_url: str = "http://127.0.0.1:8003"

    @classmethod
    def from_env(cls):
        defaults = cls()
        return cls(**{name: os.getenv(name.upper(), getattr(defaults, name)) for name in cls.__dataclass_fields__})


def create_messaging_app(*, settings=None, store=None, directory=None, producer=None, start_relay=True):
    settings = settings or Settings.from_env()
    client = None
    if store is None:
        client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=2000, socketTimeoutMS=3000, tz_aware=True)
        store = MongoStore(client[settings.mongo_db])
    directory = directory or Directory(settings)

    @asynccontextmanager
    async def lifespan(app):
        store.ensure_indexes()
        task = None
        if start_relay:
            from platform_kit.producer import ValidatingProducer

            relay = Relay(store, producer or ValidatingProducer(settings.kafka_bootstrap, "messaging-service"))

            async def publish_pending():
                while True:
                    try:
                        await asyncio.to_thread(relay.run_once)
                    except Exception as exc:
                        log.warning("Message publication deferred: %s", type(exc).__name__)
                    await asyncio.sleep(0.25)

            task = asyncio.create_task(publish_pending())
        try:
            yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            if client:
                client.close()

    app = create_app(
        "messaging-service", lifespan=lifespan, readiness_checks={"mongo": lambda: store.database.command("ping")}
    )
    app.state.settings = settings

    @app.exception_handler(PyMongoError)
    async def database_error(request, exc):
        from api_contract.app import error_response

        return error_response(
            request, 503, ErrorCode.DATABASE_UNAVAILABLE, "Message store unavailable; retry with the same client message ID"
        )

    @app.post("/threads/open")
    def open_thread(body: OpenThread, request: Request, response: Response, user: User):
        other_role = "host" if user.role == "guest" else "guest"
        if not body.participant_id.startswith(other_role + "-"):
            raise ApiError.forbidden("Conversations must be between a guest and a host")
        property_id = directory.verify(user, body, request.headers["authorization"], get_trace_id(request))
        thread, created = store.open(user, body, property_id)
        response.status_code = 201 if created else 200
        return ok(request, store.summary(thread, user.sub))

    @app.post("/threads/get")
    def get_thread(body: ThreadId, request: Request, user: User):
        return ok(request, store.summary(store.owned(body.thread_id, user), user.sub))

    @app.post("/threads/byUser")
    def by_user(body: ByUser, request: Request, user: User):
        if body.user_id != user.sub:
            raise ApiError.forbidden("Only your own inbox is accessible", ErrorCode.NOT_OWNER)
        rows, total = store.by_user(user.sub, body.page)
        return paged(request, rows, page=body.page, page_size=20, total=total)

    @app.post("/messages/send", status_code=201)
    def send_message(body: SendMessage, request: Request, response: Response, user: User):
        thread = store.owned(body.thread_id, user)
        message, replay = store.send(thread, user, body, get_trace_id(request))
        if replay:
            response.headers["Idempotent-Replay"] = "true"
        return ok(request, message)

    @app.post("/messages/list")
    def list_messages(body: ListMessages, request: Request, user: User):
        store.owned(body.thread_id, user)
        return ok(request, store.list_messages(user, body))

    return app
