from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from ..store.mongo import to_datetime

MARKET_EVENT_TYPES = (
    "property.viewed",
    "property.saved",
    "property.updated",
    "booking.requested",
    "booking.pending",
    "booking.approved",
    "booking.cancelled",
)
TOP_METRICS = ("views", "bookings", "revenue")
GEO_METRICS = ("views", "bookings")


def _payload(event: dict[str, Any]) -> dict[str, Any] | None:
    payload = event.get("payload")
    return payload if isinstance(payload, dict) else None


def _when(event: dict[str, Any]) -> datetime | None:
    try:
        return to_datetime(event.get("timestamp"))
    except (TypeError, ValueError):
        return None


def _windowed(events: list[dict[str, Any]], now: datetime, days: int) -> list[dict[str, Any]]:
    since = now - timedelta(days=days)
    rows = []
    for event in events:
        moment = _when(event)
        if moment is not None and since <= moment <= now and _payload(event) is not None:
            rows.append(event)
    return rows


def _money(value: Any) -> Decimal | None:
    if isinstance(value, bool):
        return None
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return amount if amount.is_finite() and amount >= 0 else None


def standing_bookings(events: list[dict[str, Any]], now: datetime, days: int) -> dict[str, dict[str, Any]]:
    approved: dict[str, dict[str, Any]] = {}
    for event in _windowed(events, now, days):
        payload = _payload(event)
        if event.get("event_type") != "booking.approved":
            continue
        reservation = payload.get("reservation_id")
        if isinstance(reservation, str) and isinstance(payload.get("property_id"), str):
            approved.setdefault(reservation, payload)
    for event in events:
        payload = _payload(event)
        moment = _when(event)
        if (
            event.get("event_type") == "booking.cancelled"
            and payload is not None
            and moment is not None
            and moment <= now
            and payload.get("previous_status") == "CONFIRMED"
        ):
            approved.pop(payload.get("reservation_id"), None)
    return approved


def _city_matches(payload: dict[str, Any], city: str | None) -> bool:
    if city is None:
        return True
    value = payload.get("city")
    return isinstance(value, str) and value.strip().casefold() == city.strip().casefold()


def top_properties(
    events: list[dict[str, Any]],
    metric: str,
    now: datetime,
    days: int,
    city: str | None = None,
    limit: int = 10,
) -> list[dict[str, Any]]:
    if metric not in TOP_METRICS:
        raise ValueError(f"unknown metric {metric!r}")
    totals: dict[str, Decimal] = defaultdict(Decimal)
    if metric == "views":
        for event in _windowed(events, now, days):
            payload = _payload(event)
            if (
                event.get("event_type") == "property.viewed"
                and isinstance(payload.get("property_id"), str)
                and _city_matches(payload, city)
            ):
                totals[payload["property_id"]] += 1
    else:
        for payload in standing_bookings(events, now, days).values():
            if not _city_matches(payload, city):
                continue
            if metric == "bookings":
                totals[payload["property_id"]] += 1
            else:
                amount = _money(payload.get("total"))
                if amount is not None:
                    totals[payload["property_id"]] += amount
    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))[:limit]
    return [
        {
            "property_id": property_id,
            "value": float(value.quantize(Decimal("0.01"))) if metric == "revenue" else int(value),
        }
        for property_id, value in ranked
    ]


def host_properties(events: list[dict[str, Any]], host_id: str) -> set[str]:
    owned = set()
    for event in events:
        payload = _payload(event)
        if payload is not None and payload.get("host_id") == host_id and isinstance(payload.get("property_id"), str):
            owned.add(payload["property_id"])
    return owned


def _ratio(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def funnel(
    events: list[dict[str, Any]],
    now: datetime,
    days: int,
    host_id: str | None = None,
    property_id: str | None = None,
) -> dict[str, Any]:
    scope: set[str] | None = None
    if host_id is not None:
        scope = host_properties(events, host_id)
    if property_id is not None:
        scope = {property_id} if scope is None else scope & {property_id}
    counts: Counter[str] = Counter()
    for event in _windowed(events, now, days):
        payload = _payload(event)
        if scope is not None and payload.get("property_id") not in scope:
            continue
        kind = event.get("event_type")
        if kind == "property.saved":
            if payload.get("action") == "saved":
                counts["saves"] += 1
        elif kind == "property.viewed":
            counts["views"] += 1
        elif kind == "booking.requested":
            counts["requests"] += 1
        elif kind == "booking.approved":
            counts["approved"] += 1
    return {
        "views": counts["views"],
        "saves": counts["saves"],
        "requests": counts["requests"],
        "approved": counts["approved"],
        "conversion": {
            "view_to_request": _ratio(counts["requests"], counts["views"]),
            "request_to_approved": _ratio(counts["approved"], counts["requests"]),
        },
    }


def geo_by_property(
    events: list[dict[str, Any]],
    metric: str,
    now: datetime,
    days: int,
) -> dict[str, dict[str, Any]]:
    if metric not in GEO_METRICS:
        raise ValueError(f"unknown metric {metric!r}")
    values: dict[str, dict[str, Any]] = {}

    def add(payload: dict[str, Any]) -> None:
        property_id, city = payload.get("property_id"), payload.get("city")
        if not isinstance(property_id, str):
            return
        row = values.setdefault(property_id, {"city": None, "value": 0})
        if isinstance(city, str) and city.strip():
            row["city"] = city.strip()
        row["value"] += 1

    if metric == "views":
        for event in _windowed(events, now, days):
            if event.get("event_type") == "property.viewed":
                add(_payload(event))
    else:
        for payload in standing_bookings(events, now, days).values():
            add(payload)
    return values


def geo(
    per_property: dict[str, dict[str, Any]],
    directory: dict[str, dict[str, Any] | None],
) -> list[dict[str, Any]]:
    groups: dict[tuple[str | None, str | None], dict[str, Any]] = {}
    for property_id, row in per_property.items():
        listing = directory.get(property_id) or {}
        city = row["city"] or listing.get("city")
        state = listing.get("state")
        group = groups.setdefault((city, state), {"value": 0, "lats": [], "lngs": []})
        group["value"] += row["value"]
        lat, lng = listing.get("latitude"), listing.get("longitude")
        if isinstance(lat, int | float) and isinstance(lng, int | float) and not isinstance(lat, bool):
            group["lats"].append(float(lat))
            group["lngs"].append(float(lng))
    rows = [
        {
            "city": city,
            "state": state,
            "lat": round(sum(group["lats"]) / len(group["lats"]), 6) if group["lats"] else None,
            "lng": round(sum(group["lngs"]) / len(group["lngs"]), 6) if group["lngs"] else None,
            "value": group["value"],
        }
        for (city, state), group in groups.items()
    ]
    return sorted(rows, key=lambda row: (-row["value"], row["city"] or "", row["state"] or ""))
