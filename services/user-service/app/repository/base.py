from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from ..models.guest import Guest
from ..models.host import Host


class DuplicateEmail(Exception):
    pass


class RepositoryUnavailable(Exception):
    pass


@dataclass(frozen=True)
class Credential:
    user_id: str
    password_hash: str


class UserRepository(Protocol):
    def create_guest(self, guest: Guest, password_hash: str) -> None:
        pass

    def get_guest(self, guest_id: str) -> Guest | None:
        pass

    def update_guest(self, guest_id: str, changes: dict[str, Any]) -> Guest | None:
        pass

    def soft_delete_guest(self, guest_id: str) -> bool:
        pass

    def search_guests(self, q: str | None, location: str | None, page: int, page_size: int) -> tuple[list[Guest], int]:
        pass

    def create_host(self, host: Host, password_hash: str) -> None:
        pass

    def get_host(self, host_id: str) -> Host | None:
        pass

    def update_host(self, host_id: str, changes: dict[str, Any]) -> Host | None:
        pass

    def get_credential(self, role: str, email: str) -> Credential | None: ...

    def ping(self) -> None:
        pass
