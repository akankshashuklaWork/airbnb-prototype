"""Business rules for guests and login. No HTTP and no SQL here: easy to unit-test (R-3.4)."""
from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from api_contract import ApiError, ErrorCode

from ..config import Settings
from ..models.guest import Guest, GuestCreate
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

    def get_guest(self, actor: Claims, guest_id: str) -> dict[str, Any]:
        if actor.role == "guest" and actor.sub != guest_id:
            raise ApiError.forbidden("You can only view your own profile", ErrorCode.NOT_OWNER)
        guest = self.repo.get_guest(guest_id)
        if guest is None:
            raise ApiError.not_found(ErrorCode.GUEST_NOT_FOUND, "No such guest", {"guest_id": guest_id})
        return guest.to_public() if actor.role == "host" else guest.to_response()
