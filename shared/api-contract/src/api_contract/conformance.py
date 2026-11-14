"""Route-conformance check: the routes in code must equal the endpoint list in endpoints.yaml (which mirrors the API spec).

Each service adds a one-line test:
    missing, extra = compare_routes(app, load_endpoints("booking-service")); assert not missing and not extra
"""
from __future__ import annotations

from pathlib import Path

import yaml
from fastapi import FastAPI
from fastapi.routing import APIRoute, APIWebSocketRoute

ENDPOINTS_FILE = Path(__file__).resolve().parents[2] / "endpoints.yaml"
_OPS = {("GET", "/health"), ("GET", "/ready")}


def load_endpoints(service: str, path: Path = ENDPOINTS_FILE) -> set[tuple[str, str]]:
    doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    if service not in doc:
        raise KeyError(f"{service!r} is not listed in {path.name}")
    out: set[tuple[str, str]] = set()
    for line in doc[service]:
        method, route = line.split(None, 1)
        out.add((method.upper(), route.strip()))
    return out


def _from_included_router(wrapper: object) -> set[tuple[str, str]]:
    """Routes added with ``include_router``.

    Newer FastAPI (seen on 0.162.5) no longer copies an included router's routes into ``app.routes``; it adds one
    ``_IncludedRouter`` wrapper that resolves prefixes lazily. That class is private, so if a later release removes the
    method we rely on, fail loudly instead of quietly returning fewer routes than the service really has.
    """
    contexts = getattr(wrapper, "effective_route_contexts", None)
    if contexts is None:
        raise RuntimeError(
            f"{type(wrapper).__name__} has no effective_route_contexts(); this FastAPI version changed how "
            "include_router stores routes. Update api_contract.conformance."
        )
    found: set[tuple[str, str]] = set()
    for ctx in contexts():
        original = ctx.original_route
        if isinstance(original, APIRoute):
            for method in ctx.methods - {"HEAD", "OPTIONS"}:
                found.add((method, ctx.path))
        elif isinstance(original, APIWebSocketRoute):
            found.add(("WS", ctx.starlette_route.path))
    return found


def app_routes(app: FastAPI) -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for route in app.routes:
        if isinstance(route, APIRoute):
            for method in route.methods - {"HEAD", "OPTIONS"}:
                found.add((method, route.path))
        elif isinstance(route, APIWebSocketRoute):
            found.add(("WS", route.path))
        elif type(route).__name__ == "_IncludedRouter":
            found |= _from_included_router(route)
    return found - _OPS


def compare_routes(app: FastAPI, expected: set[tuple[str, str]]) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    """Return (missing_from_code, extra_in_code), both sorted."""
    actual = app_routes(app)
    return sorted(expected - actual), sorted(actual - expected)
