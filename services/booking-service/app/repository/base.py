"""The data-access contract for the request endpoint (R-3.4). The domain talks to this protocol only.

Part 1 needs one table: `api_idempotency` (docs/database-design.md). A saved row means "this guest already sent this
Idempotency-Key for this endpoint"; replaying it returns the SAME response without publishing a second event.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol


class RepositoryUnavailable(Exception):
    """The database cannot be reached. No state changed; the caller may retry."""


class TransactionConflict(Exception):
    """MySQL chose this transaction as a deadlock victim (or a lock wait timed out). It was rolled back: run it again."""


@dataclass(frozen=True)
class IdempotencyRecord:
    request_hash: str
    status_code: int
    response_body: dict[str, Any]


class IdempotencyRepository(Protocol):
    def get(self, idem_key: str, endpoint: str, actor_id: str) -> IdempotencyRecord | None: ...

    def save(self, idem_key: str, endpoint: str, actor_id: str, record: IdempotencyRecord) -> bool:
        """Insert the record. Returns False (and changes nothing) if the key already exists."""

    def update(self, idem_key: str, endpoint: str, actor_id: str, record: IdempotencyRecord) -> None:
        """Replace a saved record (used once a two-step action such as cancel has finished its second step)."""

    def ping(self) -> None: ...
