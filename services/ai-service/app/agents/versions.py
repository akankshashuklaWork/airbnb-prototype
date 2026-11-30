from __future__ import annotations

import json
import logging
import os
from datetime import UTC, datetime
from math import isfinite
from pathlib import Path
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


class EvaluatedVersionReader:
    def __init__(self, inner: VersionReader | None, version: dict[str, Any]):
        self.inner, self.version = inner, version

    def active(self, agent: str) -> dict[str, Any] | None:
        if agent == self.version["agent"]:
            return dict(self.version)
        return self.inner.active(agent) if self.inner else None


def load_evaluated_version(path: str, agent: str, defaults: dict[str, float]) -> dict[str, Any] | None:
    try:
        version = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SystemExit(f"AI_EVALUATE_VERSION {path} cannot be read: {exc}") from exc
    if not isinstance(version, dict) or not isinstance(version.get("agent"), str):
        raise SystemExit(f"AI_EVALUATE_VERSION {path} must name its agent")
    if version["agent"] != agent:
        return None
    version_id = version.get("version_id")
    problem = weights_problem(version.get("weights"), defaults)
    if not isinstance(version_id, str) or not version_id:
        problem = problem or "version_id is missing"
    if problem:
        raise SystemExit(f"AI_EVALUATE_VERSION {path} is not usable: {problem}")
    return {"agent": agent, "version_id": version_id, "weights": dict(version["weights"])}


def version_reader(database: Database, agent: str, defaults: dict[str, float]) -> VersionReader:
    reader = MongoVersionReader(database)
    path = os.getenv("AI_EVALUATE_VERSION")
    version = load_evaluated_version(path, agent, defaults) if path else None
    if version is None:
        return reader
    log.warning("%s uses %s from %s instead of its ACTIVE version, for evaluation", agent, version["version_id"], path)
    return EvaluatedVersionReader(reader, version)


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
