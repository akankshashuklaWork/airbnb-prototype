from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from platform_kit import PermanentError

from ..repository.reservations import ReservationRepository

EVENT = "ai.results.approval"
DECISIONS = frozenset({"APPROVED_AS_IS", "EDITED", "REJECTED"})


class AiApprovalRecorder:
    def __init__(self, repo: ReservationRepository):
        self.repo = repo

    def handle(self, envelope: dict[str, Any], msg: Any = None) -> None:
        if envelope["event_type"] != EVENT:
            return
        payload = envelope["payload"]
        if payload.get("decision") not in DECISIONS:
            raise PermanentError(f"unknown approval decision {payload.get('decision')!r}")
        decided_at = datetime.fromisoformat(envelope["timestamp"].replace("Z", "+00:00")).astimezone(UTC)
        self.repo.save_ai_approval(payload["task_id"], payload["approval_id"], payload["decision"],
                                   payload["recommended_property_id"], payload["decided_by"], decided_at)
