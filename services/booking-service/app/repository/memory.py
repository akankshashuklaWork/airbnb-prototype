"""In-memory repository used by the contract tests (no database needed). Same behaviour as the MySQL one."""
from __future__ import annotations

import threading

from .base import IdempotencyRecord


class InMemoryIdempotencyRepository:
    def __init__(self) -> None:
        self._rows: dict[tuple[str, str, str], IdempotencyRecord] = {}
        self._lock = threading.Lock()

    def get(self, idem_key: str, endpoint: str, actor_id: str) -> IdempotencyRecord | None:
        return self._rows.get((idem_key, endpoint, actor_id))

    def save(self, idem_key: str, endpoint: str, actor_id: str, record: IdempotencyRecord) -> bool:
        with self._lock:
            key = (idem_key, endpoint, actor_id)
            if key in self._rows:
                return False
            self._rows[key] = record
            return True

    def update(self, idem_key: str, endpoint: str, actor_id: str, record: IdempotencyRecord) -> None:
        with self._lock:
            self._rows[(idem_key, endpoint, actor_id)] = record

    def ping(self) -> None:
        return None
