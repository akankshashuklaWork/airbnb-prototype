from __future__ import annotations

import logging
from datetime import UTC, datetime
from math import isfinite
from typing import Any, Protocol

from pymongo.database import Database

from ..harness.runner import Context

log = logging.getLogger(__name__)
WEIGHT_SUM_TOLERANCE = 1e-9


class VersionReader(Protocol):
    def active(self, agent: str) -> dict[str, Any] | None: ...


class MongoVersionReader:
    def __init__(self, database: Database):
        self.versions = database["agent_versions"]

    def active(self, agent: str) -> dict[str, Any] | None:
        return self.versions.find_one({"agent": agent, "status": "ACTIVE"}, {"_id": 0})


def weights_problem(weights: Any, defaults: dict[str, float]) -> str | None:
    if not isinstance(weights, dict):
        return "weights must be an object"
    if set(weights) != set(defaults):
        return f"weights must name exactly {sorted(defaults)}"
    for name, value in weights.items():
        if isinstance(value, bool) or not isinstance(value, int | float) or not isfinite(value) or not 0 <= value <= 1:
            return f"weight {name} must be a number from 0 to 1"
    if abs(sum(weights.values()) - 1) > WEIGHT_SUM_TOLERANCE:
        return "weights must add up to 1"
    return None


def active_weights(reader: VersionReader | None, ctx: Context, agent: str, default_version: str,
                   defaults: dict[str, float]) -> tuple[str, dict[str, float]]:
    if reader is None:
        return default_version, dict(defaults)
    ctx.guard.check("read_versions")
    version = reader.active(agent)
    if version is None:
        return default_version, dict(defaults)
    version_id = version.get("version_id")
    problem = weights_problem(version.get("weights"), defaults)
    if not isinstance(version_id, str) or not version_id:
        problem = problem or "version_id is missing"
    if problem:
        log.warning("active %s version %r is not usable (%s); using %s", agent, version_id, problem, default_version)
        return default_version, dict(defaults)
    return version_id, {name: float(version["weights"][name]) for name in defaults}


def ensure_default_version(database: Database, agent: str, version_id: str, weights: dict[str, float]) -> bool:
    from pymongo.errors import DuplicateKeyError

    versions = database["agent_versions"]
    if versions.find_one({"agent": agent, "status": "ACTIVE"}, {"_id": 1}) is not None:
        return False
    if versions.find_one({"version_id": version_id}, {"_id": 1}) is not None:
        return False
    try:
        versions.insert_one({
            "version_id": version_id,
            "agent": agent,
            "status": "ACTIVE",
            "weights": dict(weights),
            "source": "built-in default weights",
            "created_datetime": datetime.now(UTC),
        })
    except DuplicateKeyError:
        return False
    return True
