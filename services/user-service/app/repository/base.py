"""The data-access contract. The domain talks to this protocol; MySQL and in-memory implementations satisfy it (R-3.4)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from ..models.guest import Guest
from ..models.host import Host


class DuplicateEmail(Exception):
    """The email is already registered for this role."""


class RepositoryUnavailable(Exception):
    """The database cannot be reached. No state changed; the caller may retry."""


@dataclass(frozen=True)
class Credential:
    user_id: str
    password_hash: str


class UserRepository(Protocol):
    def create_guest(self, guest: Guest, password_hash: str) -> None:
        """Insert the guest and its credential atomically. Raises DuplicateEmail."""

    def get_guest(self, guest_id: str) -> Guest | None:
        """The guest, or None if unknown or soft-deleted."""

    def update_guest(self, guest_id: str, changes: dict[str, Any]) -> Guest | None:
        """Apply the changes; returns the updated guest, or None if unknown or deleted."""

    def soft_delete_guest(self, guest_id: str) -> bool:
        """Mark deleted, free the email for reuse and remove the login. False if unknown or already deleted."""

    def search_guests(self, q: str | None, location: str | None, page: int, page_size: int) -> tuple[list[Guest], int]:
        """Matching non-deleted guests for one page, plus the total match count."""

    def create_host(self, host: Host, password_hash: str) -> None:
        """Insert the host and its credential atomically. Raises DuplicateEmail."""

    def get_host(self, host_id: str) -> Host | None:
        """The host, or None if unknown."""

    def update_host(self, host_id: str, changes: dict[str, Any]) -> Host | None:
        """Apply the changes; returns the updated host, or None if unknown."""

    def get_credential(self, role: str, email: str) -> Credential | None: ...

    def ping(self) -> None:
        """Raises if the database is unreachable (used by /ready)."""
