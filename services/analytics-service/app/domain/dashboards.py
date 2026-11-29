"""Account metrics from current API snapshots and observed canonical event records."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from math import isfinite
from statistics import median

from event_contracts import get_registry

from ..clients.snapshots import STATUSES, money
from ..store.mongo import to_datetime

DECISIONS = ("APPROVED_AS_IS", "EDITED", "REJECTED")
EVENTS = {"property.viewed", "property.saved", "review.created", "message.sent", "booking.requested",
          "booking.approved", "booking.declined", "booking.cancelled", "ai.requests.created",
          "debate.round.0.opinion", "ai.results.final", "ai.results.approval"}


def valid_events(rows: list[dict], now: datetime) -> list[dict]:
    """The logger records poison messages too; a stored row is not proof of payload validity."""
    registry, valid = get_registry(), []
    for row in rows:
        kind = row.get("event_type")
        if (kind not in EVENTS or row.get("malformed") or row.get("is_dlq")
                or row.get("topic") != registry.topic_for_event_type(kind)
                or not isinstance(row.get("idempotency_key"), str) or not row["idempotency_key"]
                or not registry.payload_validators[kind].is_valid(row.get("payload"))):
            continue
        try:
            when = to_datetime(row["timestamp"]).astimezone(UTC)
            for field in registry.date_fields[kind]:
                if row["payload"].get(field) is not None:
                    date.fromisoformat(row["payload"][field])
        except (ValueError, TypeError, KeyError, OverflowError):
            continue
        if when <= now:
            valid.append({**row, "timestamp": when})
    # Domain identities also suppress replays published with a different transport key.
    seen, result = set(), []
    for row in sorted(valid, key=lambda r: (r["timestamp"], r["idempotency_key"])):
        kind, payload = row["event_type"], row["payload"]
        identity = next((payload[k] for k in ("message_id", "review_id", "approval_id", "reservation_id", "task_id")
                         if k in payload), row["idempotency_key"])
        key = (kind, identity, payload.get("agent") if kind == "debate.round.0.opinion" else None)
        if key not in seen:
            seen.add(key)
            result.append(row)
    return result


def calendar(now: datetime, days: int) -> tuple[datetime, list[str]]:
    first = now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    return first, [(first + timedelta(days=i)).date().isoformat() for i in range(days)]


def _ratio(numerator, denominator):
    return round(numerator / denominator, 4) if denominator else None


def guest_dashboard(owner: str, bookings: list[dict], rows: list[dict], now: datetime, days: int) -> dict:
    start, dates = calendar(now, days)
    bookings = {b["reservation_id"]: b for b in bookings if b["guest_id"] == owner
                and to_datetime(b["booking_datetime"]) <= now}.values()
    statuses = Counter(b["status"] for b in bookings)
    created = Counter(to_datetime(b["booking_datetime"]).date().isoformat() for b in bookings
                      if start <= to_datetime(b["booking_datetime"]))
    events = valid_events(rows, now)
    owners = {e["payload"]["task_id"]: e["payload"]["guest_id"] for e in events
              if e["event_type"] == "ai.requests.created"}
    opinions = {e["payload"]["task_id"]: e for e in events if e["event_type"] == "debate.round.0.opinion"
                and e["payload"]["agent"] == "matcher"}
    saved, decisions, scores = Counter(), Counter(), []
    for row in events:
        kind, payload, when = row["event_type"], row["payload"], row["timestamp"]
        if when < start:
            continue
        if kind == "property.saved" and payload["guest_id"] == owner:
            saved[(when.date().isoformat(), payload["action"])] += 1
        elif kind == "ai.results.approval" and payload["decided_by"] == owner:
            if owners.get(payload["task_id"], owner) == owner:
                decisions[payload["decision"]] += 1
        elif kind == "ai.results.final" and owners.get(payload["task_id"]) == owner:
            opinion = opinions.get(payload["task_id"])
            if opinion and opinion["timestamp"] <= when:
                for ranked in opinion["payload"]["ranking"]:
                    if not isinstance(ranked, dict) or ranked.get("property_id") != payload.get("recommended_property_id"):
                        continue
                    score = ranked.get("score")
                    if type(score) in (int, float) and isfinite(score) and 0 <= score <= 1:
                        scores.append(score)
                        break
    return {
        "bookings_by_day": [{"date": day, "count": created[day]} for day in dates],
        "reservation_status_summary": {status: statuses[status] for status in STATUSES},
        "saved_activity": [{"date": day, "saved": saved[(day, "saved")], "unsaved": saved[(day, "unsaved")]}
                           for day in dates],
        "avg_match_score": round(sum(scores) / len(scores), 4) if scores else None,
        "recommendation_approvals": {decision: decisions[decision] for decision in DECISIONS},
    }


def _response_minutes(events: list[dict], owner: str, start: datetime) -> list[float]:
    requests, decisions, threads = {}, {}, defaultdict(list)
    for row in events:
        kind, payload = row["event_type"], row["payload"]
        if kind == "booking.requested":
            requests[payload["reservation_id"]] = row["timestamp"]
        elif kind in ("booking.approved", "booking.declined", "booking.cancelled"):
            human = row.get("actor_id") == owner and payload.get("host_id") == owner
            if kind == "booking.approved":
                human = human and not payload["instant_book"] and payload["approved_by"] == owner
            elif kind == "booking.cancelled":
                human = human and payload["cancelled_by"] == "host"
            else:
                human = human and payload["reason_code"] == "HOST_DECLINED"
            if human:
                decisions.setdefault(payload["reservation_id"], row["timestamp"])
        elif kind == "message.sent":
            if (payload["sender_role"] == "guest" and payload["receiver_id"] == owner
                    or payload["sender_role"] == "host" and payload["sender_id"] == owner):
                threads[payload["thread_id"]].append(row)
    pairs = [(requests[rid], reply) for rid, reply in decisions.items() if rid in requests]
    for messages in threads.values():
        first = next((m for m in messages if m["payload"]["sender_role"] == "guest"), None)
        if first:
            reply = next((m for m in messages if m["payload"]["sender_role"] == "host"
                          and m["payload"]["receiver_id"] == first["payload"]["sender_id"]
                          and m["timestamp"] > first["timestamp"]), None)
            if reply:
                pairs.append((first["timestamp"], reply["timestamp"]))
    return [(reply - requested).total_seconds() / 60 for requested, reply in pairs if reply >= start and reply >= requested]


def host_dashboard(owner: str, properties: list[dict], bookings: list[dict], rows: list[dict],
                   now: datetime, days: int) -> dict:
    start, dates = calendar(now, days)
    properties = {p["property_id"]: p for p in properties}
    bookings = {b["reservation_id"]: b for b in bookings if b["host_id"] == owner and b["property_id"] in properties
                and to_datetime(b["booking_datetime"]) <= now}.values()
    events = [e for e in valid_events(rows, now)
              if (e["payload"].get("property_id") in properties
                  or e["event_type"] == "message.sent" and e["payload"].get("property_id") is None)
              and e["payload"].get("host_id", owner) == owner]
    observed = [e for e in events if e["timestamp"] >= start]
    counts = Counter(e["event_type"] for e in observed)
    views, requests, approved = (counts[k] for k in ("property.viewed", "booking.requested", "booking.approved"))
    revenue, nights, ratings = defaultdict(Decimal), set(), defaultdict(list)
    cohort = [b for b in bookings if to_datetime(b["booking_datetime"]) >= start]
    cancelled = sum(b["status"] == "CANCELLED" for b in cohort)
    for booking in bookings:
        if booking["status"] != "CONFIRMED":
            continue
        for day in dates:
            if booking["check_in"] <= day < booking["check_out"]:
                nights.add((booking["property_id"], day))
                revenue[day] += money(booking["price_breakdown"]["nightly_price"])
    for row in observed:
        if row["event_type"] == "review.created":
            ratings[row["timestamp"].date().isoformat()].append(row["payload"]["rating"])
    responses = _response_minutes(events, owner, start)
    return {
        "funnel": {"views": views, "saves": sum(e["event_type"] == "property.saved"
                    and e["payload"]["action"] == "saved" for e in observed),
                   "requests": requests, "approved": approved,
                   "conversion": {"view_to_request": _ratio(requests, views),
                                  "request_to_approved": _ratio(approved, requests)}},
        "occupancy_rate": _ratio(len(nights), len(properties) * days),
        "avg_nightly_price": float(sum(money(p["nightly_price"]) for p in properties.values()) / len(properties))
        if properties else None,
        "revenue_trend": [{"date": day, "amount": float(revenue[day].quantize(Decimal("0.01")))} for day in dates],
        "cancellations": {"count": cancelled, "rate": _ratio(cancelled, len(cohort))},
        "rating_trend": [{"date": day, "avg": round(sum(ratings[day]) / len(ratings[day]), 4)
                          if ratings[day] else None} for day in dates],
        "response_time": {"avg_minutes": round(sum(responses) / len(responses), 3) if responses else None,
                          "p50_minutes": round(median(responses), 3) if responses else None},
    }
