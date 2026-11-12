"""Cross-field payload rules that a JSON Schema cannot express (run after schema validation)."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

Rule = Callable[[dict[str, Any]], "str | None"]


def dates_ordered(first: str, second: str) -> Rule:
    """`second` must be strictly after `first` (ISO dates compare correctly as strings)."""

    def rule(payload: dict[str, Any]) -> str | None:
        a, b = payload.get(first), payload.get(second)
        if isinstance(a, str) and isinstance(b, str) and b <= a:
            return f"payload.{second} must be after payload.{first}"
        return None

    return rule


_STAY = dates_ordered("check_in", "check_out")

RULES: dict[str, list[Rule]] = {
    "booking.requested": [_STAY],
    "booking.pending": [_STAY],
    "booking.rejected": [_STAY],
    "booking.approved": [_STAY],
    "booking.declined": [_STAY],
    "booking.cancelled": [_STAY],
    "waitlist.joined": [_STAY],
    "waitlist.offered": [_STAY],
    "availability.updated": [dates_ordered("start_date", "end_date")],
}
