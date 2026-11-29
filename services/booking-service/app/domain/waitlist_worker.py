from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from event_contracts import make_envelope
from platform_kit import PermanentError, TransientError

from ..repository.waitlist import WaitlistRepository
from .ledger import AvailabilityLedger, DatesUnavailableError
from .waitlist import OFFER_WINDOW


def _event_trace_id(entry: dict[str, Any]) -> str:
    return entry.get("offer_trace_id") or entry.get("trace_id") or f"trace-{uuid.uuid4()}"


class WaitlistWorker:
    def __init__(self, repository: WaitlistRepository, ledger: AvailabilityLedger):
        self._repository, self._ledger = repository, ledger

    def handle(self, envelope: dict[str, Any], msg: Any = None) -> None:
        event_type, payload = envelope["event_type"], envelope["payload"]
        if event_type == "booking.cancelled":
            if not payload.get("nights_released"):
                return
            trigger_id = payload["reservation_id"]
            self._offer_available(
                payload["property_id"],
                payload["check_in"],
                payload["check_out"],
                trigger_id,
                envelope["trace_id"],
            )
        elif event_type == "availability.updated":
            if payload.get("action") != "RELEASE" or payload.get("source") != "RESERVATION":
                return
            trigger_id = payload.get("reservation_id")
            if not trigger_id:
                return
            self._offer_available(
                payload["property_id"],
                payload["start_date"],
                payload["end_date"],
                trigger_id,
                envelope["trace_id"],
            )
        elif event_type == "waitlist.expired":
            entry = self._repository.get(payload["waitlist_id"])
            if entry is not None and entry.get("offer_triggered_by_reservation_id"):
                self._offer_available(
                    entry["property_id"],
                    entry["check_in"],
                    entry["check_out"],
                    entry["offer_triggered_by_reservation_id"],
                    envelope["trace_id"],
                )

    def sweep(self, now: datetime | None = None) -> None:
        current = now or datetime.now(UTC)
        for entry in self._repository.claim_expired(current):
            self._release_and_advance(entry)
        for entry in self._repository.releasing():
            self._release_and_advance(entry)
        offering_by_property: dict[str, list[dict[str, Any]]] = {}
        for property_id in self._pending_properties():
            offering_by_property[property_id] = self._repository.offering(property_id)
        for property_id, entries in offering_by_property.items():
            if not entries:
                continue
            with self._repository.property_lock(property_id):
                for entry in entries:
                    self._place_offer(entry, current)

    def _pending_properties(self) -> set[str]:
        property_ids = set(self._repository.offering_properties())
        for entry in self._repository.releasing():
            property_ids.add(entry["property_id"])
        return property_ids

    def _offer_available(
        self,
        property_id: str,
        start_date: str,
        end_date: str,
        trigger_id: str,
        trace_id: str,
    ) -> None:
        from datetime import date

        start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
        with self._repository.property_lock(property_id):
            excluded: set[str] = set()
            for entry in self._repository.offering(property_id):
                if entry["check_in"] < end and entry["check_out"] > start:
                    self._place_offer(entry, datetime.now(UTC))
            while True:
                entry = self._repository.claim_next(property_id, start, end, trigger_id, trace_id, excluded)
                if entry is None:
                    return
                if not self._place_offer(entry, datetime.now(UTC)):
                    excluded.add(entry["waitlist_id"])

    def _place_offer(self, entry: dict[str, Any], now: datetime) -> bool:
        offer_id = entry.get("offer_reservation_id")
        if not offer_id:
            return False
        try:
            self._ledger.reserve(entry["property_id"], offer_id, entry["check_in"], entry["check_out"])
        except DatesUnavailableError:
            self._repository.reset_offer(entry["waitlist_id"], offer_id)
            return False
        except (TransientError, PermanentError):
            raise

        expires_at = now.astimezone(UTC) + OFFER_WINDOW
        event_type = "waitlist.offered"
        envelope = make_envelope(
            event_type,
            "waitlist_entry",
            entry["waitlist_id"],
            {
                "waitlist_id": entry["waitlist_id"],
                "property_id": entry["property_id"],
                "guest_id": entry["guest_id"],
                "check_in": entry["check_in"].isoformat(),
                "check_out": entry["check_out"].isoformat(),
                "offer_expires_at": expires_at.isoformat().replace("+00:00", "Z"),
                "triggered_by_reservation_id": entry["offer_triggered_by_reservation_id"],
            },
            actor_id="waitlist-worker",
            idempotency_key=f"{event_type}-{entry['waitlist_id']}-{offer_id}",
            trace_id=_event_trace_id(entry),
        )
        offered = self._repository.mark_offered(entry["waitlist_id"], offer_id, expires_at, envelope)
        if not offered:
            self._ledger.release(entry["property_id"], offer_id)
            return False
        return True

    def _release_and_advance(self, entry: dict[str, Any]) -> None:
        offer_id = entry.get("offer_reservation_id")
        if offer_id:
            self._ledger.release(entry["property_id"], offer_id)
        event = None
        if entry.get("offer_release_target") == "EXPIRED":
            event_type = "waitlist.expired"
            event = make_envelope(
                event_type,
                "waitlist_entry",
                entry["waitlist_id"],
                {
                    "waitlist_id": entry["waitlist_id"],
                    "property_id": entry["property_id"],
                    "guest_id": entry["guest_id"],
                    "reason": entry.get("offer_release_reason") or "OFFER_TIMEOUT",
                },
                actor_id="waitlist-worker",
                idempotency_key=f"{event_type}-{entry['waitlist_id']}-{offer_id}",
                trace_id=_event_trace_id(entry),
            )
        finished = self._repository.finish_release(entry["waitlist_id"], offer_id or "", event)
        if finished is None:
            return
        if finished.get("offer_triggered_by_reservation_id"):
            self._offer_available(
                finished["property_id"],
                finished["check_in"].isoformat(),
                finished["check_out"].isoformat(),
                finished["offer_triggered_by_reservation_id"],
                _event_trace_id(finished),
            )
