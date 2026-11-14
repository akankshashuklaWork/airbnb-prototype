"""user-service (port 8001, owner M1). Run from this folder:

    (the runnable `app` is wired to MySQL in the repository PR)
"""
from __future__ import annotations

from api_contract import ErrorCode, create_app, error_response
from fastapi import FastAPI, Request

from .api import auth, guests
from .config import Settings, load_settings
from .domain.users import UserService
from .repository.base import RepositoryUnavailable, UserRepository


def create_user_app(repo: UserRepository, settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    app = create_app("user-service", readiness_checks={"mysql": repo.ping})
    app.state.service = UserService(repo, settings)

    @app.exception_handler(RepositoryUnavailable)
    async def _db_down(request: Request, exc: RepositoryUnavailable):
        return error_response(request, 503, ErrorCode.DATABASE_UNAVAILABLE, "Database unavailable; no state changed, retry")

    app.include_router(auth.router)
    app.include_router(guests.router)
    return app

