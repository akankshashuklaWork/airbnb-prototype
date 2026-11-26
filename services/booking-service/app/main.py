"""booking-service API (port 8003, owner M3). Run from this folder:

    PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src \
      ../../.venv/bin/uvicorn app.main:app --port 8003 --reload

POST /bookings/request (US-19) and the read endpoints get, byGuest, byProperty (US-20 part A). The worker runs as
its own process (app.worker.run); approve, decline and cancel come in later PRs.
"""

from __future__ import annotations

from api_contract import ErrorCode, create_app, error_response
from fastapi import FastAPI, Request
from platform_kit import ValidatingProducer

from .api import bookings
from .api import reservations as reservations_api
from .clients.property_client import HttpPropertyDirectory
from .config import Settings, load_settings
from .domain.bookings import BookingService, Publisher
from .domain.queries import ReservationQueries
from .domain.worker import PropertyDirectory
from .repository.base import IdempotencyRepository, RepositoryUnavailable
from .repository.mysql import MySQLIdempotencyRepository
from .repository.reads import ReservationReader
from .repository.reservations_mysql import MySQLReservationRepository


def create_booking_app(
    repo: IdempotencyRepository | None = None,
    publisher: Publisher | None = None,
    settings: Settings | None = None,
    reservations: ReservationReader | None = None,
    directory: PropertyDirectory | None = None,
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
    app.state.queries = ReservationQueries(
        reservations or MySQLReservationRepository(settings),
        directory or HttpPropertyDirectory(settings.property_service_url),
    )

    @app.exception_handler(RepositoryUnavailable)
    async def _db_down(request: Request, exc: RepositoryUnavailable):
        return error_response(request, 503, ErrorCode.DATABASE_UNAVAILABLE, "Database unavailable; no state changed, retry")

    app.include_router(bookings.router)
    app.include_router(reservations_api.router)
    return app


app = create_booking_app()
