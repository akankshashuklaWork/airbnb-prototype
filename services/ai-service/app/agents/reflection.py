from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass, field
from math import isfinite
from typing import Any

from platform_kit import PermanentError

CHECK_NAMES = ("constraint", "evidence", "risk", "conflict", "action")
REVISABLE = frozenset({"constraint", "evidence", "risk"})
SCORE_TOLERANCE = 0.000001


@dataclass(frozen=True)
class Finding:
    name: str
    passed: bool
    note: str
    property_ids: tuple[str, ...] = field(default=())

    def public(self) -> dict[str, Any]:
        return {"name": self.name, "passed": self.passed, "note": self.note}


Checks = Callable[[list[dict[str, Any]]], list[Finding]]


def reflection_enabled() -> bool:
    value = os.getenv("AI_REFLECTION", "on").strip().casefold()
    if value not in ("on", "off"):
        raise PermanentError("AI_REFLECTION must be on or off")
    return value == "on"


def reflect(ranking: list[dict[str, Any]], checks: Checks) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    initial = _run(checks, ranking)
    record: dict[str, Any] = {"cycles": 1, "checks": [item.public() for item in initial]}
    failed = [item for item in initial if not item.passed]
    if not failed:
        return ranking, {**record, "action": "KEEP", "reason": "All five checks passed on the first pass."}
    names = ", ".join(item.name for item in failed)
    if any(item.name not in REVISABLE or not item.property_ids for item in failed):
        return ranking, {**record, "action": "REJECT",
                         "reason": f"Failed {names}; this cannot be fixed by dropping properties."}
    dropped = sorted({property_id for item in failed for property_id in item.property_ids})
    revised = [item for item in ranking if item["property_id"] not in set(dropped)]
    if not revised:
        return ranking, {**record, "action": "REJECT",
                         "reason": f"Failed {names}; dropping {', '.join(dropped)} would leave no property."}
    after = _run(checks, revised)
    record["revision"] = {"dropped": dropped, "checks": [item.public() for item in after]}
    still = [item.name for item in after if not item.passed]
    if still:
        return ranking, {**record, "action": "REJECT",
                         "reason": f"Failed {names}; after one revision {', '.join(still)} still failed."}
    return revised, {**record, "action": "REVISE",
                     "reason": f"Failed {names}; dropped {', '.join(dropped)} and all five checks passed."}


def _run(checks: Checks, ranking: list[dict[str, Any]]) -> list[Finding]:
    findings = checks(ranking)
    if tuple(item.name for item in findings) != CHECK_NAMES:
        raise PermanentError("reflection must run the constraint, evidence, risk, conflict and action checks in order")
    return findings


def finding(name: str, offending: list[str], ok: str, bad: str) -> Finding:
    if not offending:
        return Finding(name, True, ok)
    return Finding(name, False, f"{bad}: {', '.join(offending)}.", tuple(offending))


def hard_constraint_problems(item: dict[str, Any], requirements: dict[str, Any]) -> list[str]:
    problems = []
    city = requirements.get("city")
    if isinstance(city, str) and str(item.get("city", "")).strip().casefold() != city.strip().casefold():
        problems.append("city")
    guests = requirements.get("guests")
    capacity = item.get("capacity")
    if isinstance(guests, int) and (not isinstance(capacity, int) or capacity < guests):
        problems.append("capacity")
    types = {value.strip().casefold() for value in requirements.get("property_types") or [] if isinstance(value, str)}
    if types and str(item.get("property_type", "")).strip().casefold() not in types:
        problems.append("property_type")
    minimum = requirements.get("min_rating")
    rating = item.get("rating")
    if minimum is not None and not _finite(minimum):
        raise PermanentError("min_rating requirement must be a finite number")
    if minimum is not None and (not _finite(rating) or float(rating) < float(minimum)):
        problems.append("min_rating")
    return problems


def constraint_finding(ranking: list[dict[str, Any]], pool: dict[str, Any]) -> Finding:
    by_id = {item["property_id"]: item for item in pool["properties"]}
    offending = [
        entry["property_id"] for entry in ranking
        if entry["property_id"] not in by_id or hard_constraint_problems(by_id[entry["property_id"]], pool["requirements"])
    ]
    return finding("constraint", offending,
                   "Every ranked property meets the city, guest count, property type and minimum rating.",
                   "These ranked properties break a hard requirement")


def conflict_finding(ranking: list[dict[str, Any]]) -> Finding:
    ids = [entry["property_id"] for entry in ranking]
    scores = [entry["score"] for entry in ranking]
    problems = []
    if len(set(ids)) != len(ids):
        problems.append("a property is ranked twice")
    if any(not _finite(score) or not 0 <= score <= 1 for score in scores):
        problems.append("a score is outside 0 to 1")
    elif scores != sorted(scores, reverse=True):
        problems.append("the ranking is not sorted by score")
    if problems:
        return Finding("conflict", False, f"The ranking contradicts itself: {'; '.join(problems)}.")
    return Finding("conflict", True, "Each property is ranked once and the order follows the scores.")


def action_finding(ranking: list[dict[str, Any]], pool_ids: set[str]) -> Finding:
    if not ranking:
        return Finding("action", False, "There is no property to recommend.")
    outside = [entry["property_id"] for entry in ranking if entry["property_id"] not in pool_ids]
    if outside:
        return Finding("action", False, f"These properties are not in this task's pool: {', '.join(outside)}.")
    return Finding("action", True,
                   "The output is a ranking of this task's pool only; booking needs a human approval.")


def _finite(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, int | float) and isfinite(value)
