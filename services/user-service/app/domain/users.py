"""Business rules for guests and login. No HTTP and no SQL here: easy to unit-test (R-3.4)."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from api_contract import ApiError, ErrorCode

from ..config import Settings
from ..models.guest import Guest, GuestCreate, GuestSearch, GuestUpdate
from ..models.host import Host, HostCreate, HostUpdate
from ..repository.base import DuplicateEmail, UserRepository
from .security import Claims, hash_password, issue_token, verify_password


class UserService:
    def __init__(self, repo: UserRepository, settings: Settings) -> None:
        self.repo = repo
        self.settings = settings
        # Compared against when the email is unknown, so "no such user" and "wrong password" take similar time.
        self._dummy_hash = hash_password("not-a-real-password", settings.bcrypt_rounds)

    def register_guest(self, data: GuestCreate) -> Guest:
        guest = Guest(
            guest_id=f"guest-{uuid.uuid4()}",
            first_name=data.first_name, last_name=data.last_name, email=data.email, phone=data.phone,
            location=data.location, profile_photo_url=data.profile_photo_url, preferences=data.preferences,
            profile_created_datetime=datetime.now(UTC),
        )
        try:
            self.repo.create_guest(guest, hash_password(data.password, self.settings.bcrypt_rounds))
        except DuplicateEmail as exc:  # the database UNIQUE KEY is the final judge, even under a race
            raise ApiError.conflict(ErrorCode.DUPLICATE_EMAIL, "An account with this email already exists") from exc
        return guest

    def login(self, email: str, password: str, role: str) -> dict[str, Any]:
        credential = self.repo.get_credential(role, email)
        stored = credential.password_hash if credential else self._dummy_hash
        if not verify_password(password, stored) or credential is None:
            raise ApiError.unauthenticated("Email or password is incorrect")  # same message for both cases
        return {
            "token": issue_token(self.settings, credential.user_id, role),
            "expires_in": self.settings.jwt_ttl_seconds,
            "user": {"id": credential.user_id, "role": role},
        }

    def update_guest(self, actor: Claims, data: GuestUpdate) -> dict[str, Any]:
        self._require_self(actor, data.guest_id, "update")
        guest = self.repo.update_guest(data.guest_id, data.changes())
        if guest is None:
            raise ApiError.not_found(ErrorCode.GUEST_NOT_FOUND, "No such guest", {"guest_id": data.guest_id})
        return guest.to_response()

    def delete_guest(self, actor: Claims, guest_id: str) -> dict[str, Any]:
        self._require_self(actor, guest_id, "delete")
        if not self.repo.soft_delete_guest(guest_id):
            raise ApiError.not_found(ErrorCode.GUEST_NOT_FOUND, "No such guest", {"guest_id": guest_id})
        return {"deleted": True}

    def search_guests(self, actor: Claims, query: GuestSearch) -> tuple[list[dict[str, Any]], int]:
        if actor.role != "host":
            raise ApiError.forbidden("Only hosts can search guests")
        guests, total = self.repo.search_guests(query.q, query.location, query.page, query.page_size)
        return [g.to_public() for g in guests], total

    @staticmethod
    def _require_self(actor: Claims, guest_id: str, verb: str) -> None:
        if actor.role != "guest":
            raise ApiError.forbidden(f"Only the guest can {verb} their profile")
        if actor.sub != guest_id:
            raise ApiError.forbidden(f"You can only {verb} your own profile", ErrorCode.NOT_OWNER)

    def get_guest(self, actor: Claims, guest_id: str) -> dict[str, Any]:
        if actor.role == "guest" and actor.sub != guest_id:
            raise ApiError.forbidden("You can only view your own profile", ErrorCode.NOT_OWNER)
        guest = self.repo.get_guest(guest_id)
        if guest is None:
            raise ApiError.not_found(ErrorCode.GUEST_NOT_FOUND, "No such guest", {"guest_id": guest_id})
        return guest.to_public() if actor.role == "host" else guest.to_response()

    # ------------------------------------------------------------------ hosts (US-02)
    def register_host(self, data: HostCreate) -> Host:
        host = Host(
            host_id=f"host-{uuid.uuid4()}", name=data.name, email=data.email, phone=data.phone,
            profile_photo_url=data.profile_photo_url, host_since=datetime.now(UTC).date(),
        )
        try:
            self.repo.create_host(host, hash_password(data.password, self.settings.bcrypt_rounds))
        except DuplicateEmail as exc:
            raise ApiError.conflict(ErrorCode.DUPLICATE_EMAIL, "An account with this email already exists") from exc
        return host

    def get_host(self, actor: Claims, host_id: str) -> dict[str, Any]:
        host = self.repo.get_host(host_id)
        if host is None:
            raise ApiError.not_found(ErrorCode.HOST_NOT_FOUND, "No such host", {"host_id": host_id})
        is_self = actor.role == "host" and actor.sub == host_id
        return host.to_response() if is_self else host.to_public()

    def update_host(self, actor: Claims, data: HostUpdate) -> dict[str, Any]:
        if actor.role != "host":
            raise ApiError.forbidden("Only the host can update their profile")
        if actor.sub != data.host_id:
            raise ApiError.forbidden("You can only update your own profile", ErrorCode.NOT_OWNER)
        host = self.repo.update_host(data.host_id, data.changes())
        if host is None:
            raise ApiError.not_found(ErrorCode.HOST_NOT_FOUND, "No such host", {"host_id": data.host_id})
        return host.to_response()
