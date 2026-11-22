"""In-memory repository for unit tests only. The lock makes the uniqueness check atomic, like the real UNIQUE KEY."""
from __future__ import annotations

import threading
from typing import Any

from ..models.guest import Guest
from ..models.host import Host
from .base import Credential, DuplicateEmail


class InMemoryUserRepository:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._guests: dict[str, Guest] = {}
        self._hosts: dict[str, Host] = {}
        self._credentials: dict[tuple[str, str], Credential] = {}

    def create_guest(self, guest: Guest, password_hash: str) -> None:
        with self._lock:
            if ("guest", guest.email) in self._credentials:
                raise DuplicateEmail(guest.email)
            self._guests[guest.guest_id] = guest
            self._credentials[("guest", guest.email)] = Credential(guest.guest_id, password_hash)

    def get_guest(self, guest_id: str) -> Guest | None:
        return self._guests.get(guest_id)

    def update_guest(self, guest_id: str, changes: dict[str, Any]) -> Guest | None:
        with self._lock:
            guest = self._guests.get(guest_id)
            if guest is None:
                return None
            self._guests[guest_id] = guest.model_copy(update=changes)
            return self._guests[guest_id]

    def soft_delete_guest(self, guest_id: str) -> bool:
        with self._lock:
            guest = self._guests.pop(guest_id, None)
            if guest is None:
                return False
            self._credentials.pop(("guest", guest.email), None)
            return True

    def search_guests(self, q: str | None, location: str | None, page: int, page_size: int) -> tuple[list[Guest], int]:
        needle = q.lower() if q else None
        hits = [
            g for g in sorted(self._guests.values(), key=lambda g: (g.last_name.lower(), g.first_name.lower(), g.guest_id))
            if (needle is None or any(v.lower().startswith(needle) for v in (g.first_name, g.last_name, g.email)))
            and (location is None or (g.location or "").lower().startswith(location.lower()))
        ]
        start = (page - 1) * page_size
        return hits[start:start + page_size], len(hits)

    def create_host(self, host: Host, password_hash: str) -> None:
        with self._lock:
            if ("host", host.email) in self._credentials:
                raise DuplicateEmail(host.email)
            self._hosts[host.host_id] = host
            self._credentials[("host", host.email)] = Credential(host.host_id, password_hash)

    def get_host(self, host_id: str) -> Host | None:
        return self._hosts.get(host_id)

    def update_host(self, host_id: str, changes: dict[str, Any]) -> Host | None:
        with self._lock:
            host = self._hosts.get(host_id)
            if host is None:
                return None
            self._hosts[host_id] = host.model_copy(update=changes)
            return self._hosts[host_id]

    def get_credential(self, role: str, email: str) -> Credential | None:
        return self._credentials.get((role, email))

    def ping(self) -> None:
        return None
