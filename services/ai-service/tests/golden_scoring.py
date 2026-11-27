"""REQ-AI-02 scoring: how many of the 20 golden requests does a parser turn into EXACTLY the expected requirements?

A request counts only if every one of the ten fields matches (list fields as sets) and, where the golden file says so,
the parser also reports a warning. Used by the unit test (rules fallback, at least 15 of 20) and by golden_eval.py (the
real LLM, at least 18 of 20).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

GOLDEN_FILE = Path(__file__).parent / "golden" / "parser_requests.json"
LIST_FIELDS = ("required_amenities", "property_types", "soft_preferences")


def load_golden() -> list[dict[str, Any]]:
    return json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))["requests"]


def differences(expected: dict[str, Any], actual: dict[str, Any]) -> dict[str, tuple[Any, Any]]:
    wrong = {}
    for field, want in expected.items():
        got = actual.get(field)
        if field in LIST_FIELDS:
            want, got = sorted(want), sorted(got or [])
        if got != want:
            wrong[field] = (want, got)
    return wrong


def score(parse: Callable[[str], Any]) -> tuple[int, list[dict[str, Any]]]:
    """`parse` returns a ParsedRequest. Returns (number correct, one record per request with what was wrong)."""
    records, correct = [], 0
    for case in load_golden():
        parsed = parse(case["request"])
        wrong = differences(case["expected"], parsed.requirements.model_dump(mode="json"))
        if case["expects_warning"] and not parsed.warnings:
            wrong["warnings"] = ("at least one", [])
        if not wrong:
            correct += 1
        records.append({"id": case["id"], "request": case["request"], "method": parsed.parser["method"], "wrong": wrong})
    return correct, records
