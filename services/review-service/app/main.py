"""Review REST API. Run uvicorn app.main:create_review_app --factory --port 8005."""

import asyncio
import logging
import os
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated

from api_contract import ApiError, ErrorCode, create_app, get_trace_id, ok, paged
from fastapi import Depends, Request
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from .directory import Directory
from .models import ByProperty, CreateReview, Respond, ReviewId
from .relay import Relay
from .security import Caller, caller
from .store import MongoStore, public_review

log = logging.getLogger(__name__)
User = Annotated[Caller, Depends(caller)]


@dataclass(frozen=True)
class Settings:
    jwt_secret: str = "change-me-dev-only"
    mongo_url: str = "mongodb://127.0.0.1:27017"
    mongo_db: str = "rental_mongo"
    kafka_bootstrap: str = "127.0.0.1:9092"
    property_url: str = "http://127.0.0.1:8002"
    booking_url: str = "http://127.0.0.1:8003"

    @classmethod
    def from_env(cls):
        defaults = cls()
        return cls(**{name: os.getenv(name.upper(), getattr(defaults, name)) for name in cls.__dataclass_fields__})


def create_review_app(*, settings=None, store=None, directory=None, producer=None, start_relay=True, today=None):
    settings = settings or Settings.from_env()
    client = None
    if store is None:
        client = MongoClient(settings.mongo_url, serverSelectionTimeoutMS=2000, socketTimeoutMS=3000, tz_aware=True)
        store = MongoStore(client[settings.mongo_db])
    directory = directory or Directory(settings)
    today = today or (lambda: datetime.now(UTC).date())

    @asynccontextmanager
    async def lifespan(app):
        store.ensure_indexes()
        task = None
        if start_relay:
            from platform_kit.producer import ValidatingProducer

            relay = Relay(store, producer or ValidatingProducer(settings.kafka_bootstrap, "review-service"))

            async def publish_pending():
                while True:
                    try:
                        await asyncio.to_thread(relay.run_once)
                    except Exception as exc:
                        log.warning("Review publication deferred: %s", type(exc).__name__)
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

    app = create_app("review-service", lifespan=lifespan, readiness_checks={"mongo": lambda: store.database.command("ping")})
    app.state.settings = settings

    @app.exception_handler(PyMongoError)
    async def database_error(request, exc):
        from api_contract.app import error_response

        return error_response(request, 503, ErrorCode.DATABASE_UNAVAILABLE, "Review store unavailable; retry your request")

    @app.post("/reviews/create", status_code=201)
    def create_review(body: CreateReview, request: Request, user: User):
        if user.role != "guest":
            raise ApiError.forbidden("Only guests can review stays")
        stay = directory.reservation(body.reservation_id, request.headers["authorization"], get_trace_id(request))
        if stay["guest_id"] != user.sub:
            raise ApiError.forbidden("This reservation belongs to another guest", ErrorCode.NOT_OWNER)
        if stay["status"] != "CONFIRMED" or stay["check_out"] > today():
            raise ApiError.unprocessable(
                ErrorCode.STAY_NOT_COMPLETED, "Only confirmed stays that have checked out can be reviewed"
            )
        return ok(request, store.create(body, stay, get_trace_id(request)))

    @app.post("/reviews/get")
    def get_review(body: ReviewId, request: Request):
        return ok(request, public_review(store.get(body.review_id)))

    @app.post("/reviews/byProperty")
    def by_property(body: ByProperty, request: Request):
        rows, total, summary = store.by_property(body)
        if summary["count"] == 0:
            directory.property(body.property_id, None, get_trace_id(request))
        return paged(request, rows, page=body.page, page_size=body.page_size, total=total) | {"summary": summary}

    @app.post("/reviews/respond")
    def respond(body: Respond, request: Request, user: User):
        if user.role != "host":
            raise ApiError.forbidden("Only the property's host can reply")
        review = store.get(body.review_id)
        listing = directory.property(review["property_id"], request.headers["authorization"], get_trace_id(request))
        if listing["host_id"] != user.sub:
            raise ApiError.forbidden("This property belongs to another host", ErrorCode.NOT_OWNER)
        return ok(request, store.respond(review, body, user.sub, get_trace_id(request)))

    return app
