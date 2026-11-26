"""booking-service API (port 8003, owner M3). Run from this folder:

    PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src \
      ../../.venv/bin/uvicorn app.main:app --port 8003 --reload

US-19 part 1 only: POST /bookings/request. Worker, approve/decline/cancel and the rest of the endpoints come in later PRs.
"""
from __future__ import annotations

from api_contract import ErrorCode, create_app, error_response
from fastapi import FastAPI, Request
from platform_kit import ValidatingProducer

from .api import bookings
from .config import Settings, load_settings
from .domain.bookings import BookingService, Publisher
from .repository.base import IdempotencyRepository, RepositoryUnavailable
from .repository.mysql import MySQLIdempotencyRepository


def create_booking_app(
    repo: IdempotencyRepository | None = None,
    publisher: Publisher | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    settings = settings or load_settings()
    repo = repo or MySQLIdempotencyRepository(settings)  # connects per request, so importing this module needs no database
    holder: dict[str, Publisher] = {}

    def get_publisher() -> Publisher:
        if publisher is not None:
            return publisher
        if "p" not in holder:  # built on first use: importing the app must not need Kafka
            holder["p"] = ValidatingProducer(settings.kafka_bootstrap, "booking-service")
        return holder["p"]

    app = create_app("booking-service", readiness_checks={"mysql": repo.ping})
    app.state.settings = settings
    app.state.service = BookingService(repo, get_publisher)

    @app.exception_handler(RepositoryUnavailable)
    async def _db_down(request: Request, exc: RepositoryUnavailable):
        return error_response(request, 503, ErrorCode.DATABASE_UNAVAILABLE, "Database unavailable; no state changed, retry")

    app.include_router(bookings.router)
    return app


app = create_booking_app()
