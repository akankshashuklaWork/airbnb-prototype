"""property-service (port 8002, owner M2). Run from this folder:

    PYTHONPATH=../../shared/event-contracts/src:../../shared/platform/src:../../shared/api-contract/src \
      ../../.venv/bin/uvicorn app.main:app --port 8002 --reload
"""
from __future__ import annotations

from api_contract import ErrorCode, create_app, error_response
from fastapi import FastAPI, Request

from .api import properties
from .cache import SearchCache, connect_redis
from .config import Settings, load_settings
from .domain.availability import AvailabilityService
from .domain.listings import ListingService
from .domain.saved import SavedService
from .repository.base import PropertyRepository, RepositoryUnavailable
from .repository.mysql import MySQLPropertyRepository


def create_property_app(repo: PropertyRepository | None = None, settings: Settings | None = None,
                        cache: SearchCache | None = None) -> FastAPI:
    settings = settings or load_settings()
    if cache is None:  # the real app gets Redis; a test that passes its own repo passes its own cache too (or none)
        client = connect_redis(settings.redis_url, settings.redis_timeout) if repo is None else None
        cache = SearchCache(client, ttl=settings.search_cache_ttl)
    repo = repo or MySQLPropertyRepository(settings)  # connects per request: importing needs no database
    app = create_app("property-service", readiness_checks={"mysql": repo.ping})  # Redis is optional: not a readiness check
    app.state.settings = settings
    app.state.search_cache = cache
    app.state.service = ListingService(repo, cache)
    app.state.availability = AvailabilityService(repo, cache)
    app.state.saved = SavedService(repo)  # saving changes no search result, so it needs no cache invalidation

    @app.exception_handler(RepositoryUnavailable)
    async def _db_down(request: Request, exc: RepositoryUnavailable):
        return error_response(request, 503, ErrorCode.DATABASE_UNAVAILABLE, "Database unavailable; no state changed, retry")

    app.include_router(properties.router)
    return app


app = create_property_app()
