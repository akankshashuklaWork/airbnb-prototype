"""Idempotency stores (R-6.15, ADR-004).

Consumers that write MySQL implement `IdempotencyStore` with the `processed_events` table and — importantly — insert the
marker in the SAME transaction as the business write (set `record_after_success=False` on the processor and let the
handler do it). The in-memory store below is for unit tests and the S0 smoke test only.
"""
from __future__ import annotations

import threading
from typing import Protocol


class IdempotencyStore(Protocol):
    def is_done(self, consumer_group: str, idempotency_key: str) -> bool: ...

    def mark_done(self, consumer_group: str, idempotency_key: str, trace_id: str) -> None: ...


class InMemoryIdempotencyStore:
    def __init__(self) -> None:
        self._done: set[tuple[str, str]] = set()
        self._lock = threading.Lock()

    def is_done(self, consumer_group: str, idempotency_key: str) -> bool:
        with self._lock:
            return (consumer_group, idempotency_key) in self._done

    def mark_done(self, consumer_group: str, idempotency_key: str, trace_id: str) -> None:
        with self._lock:
            self._done.add((consumer_group, idempotency_key))
