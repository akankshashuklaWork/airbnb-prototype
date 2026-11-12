"""Bounded retry schedule (ADR-014): 3 attempts total, waits 0.5 s then 1 s (then 2 s if more attempts are configured)."""
from __future__ import annotations

import random
from collections.abc import Callable, Sequence

DEFAULT_BACKOFF: tuple[float, ...] = (0.5, 1.0, 2.0)
DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_JITTER = 0.2


def compute_backoff(
    failed_attempt: int,
    schedule: Sequence[float] = DEFAULT_BACKOFF,
    jitter: float = DEFAULT_JITTER,
    rng: Callable[[], float] = random.random,
) -> float:
    """Seconds to wait after `failed_attempt` (1-based) failed. +/- `jitter` fraction of random spread."""
    if failed_attempt < 1:
        raise ValueError("failed_attempt is 1-based")
    base = schedule[min(failed_attempt - 1, len(schedule) - 1)]
    return base * (1 + jitter * (2 * rng() - 1))
