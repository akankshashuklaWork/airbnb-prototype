"""The risk signals, computed from what the booking and review services published (brief 7.1, Review and Risk Agent).

Pure functions: given the stored facts about a host's reservations and a property's reviews, return the document the risk
agent reads (`property_features`, docs/database-design.md). Nothing here is random or synthetic.

Definitions (each is a number the risk agent compares with its own threshold):
  stay                  a reservation of the host that reached CONFIRMED (`booking.approved`)
  host_cancel_rate      confirmed stays the HOST later cancelled, divided by stays
  response_time         median minutes from `booking.pending` to the host's approve or decline, over requests the host
                        decided by hand (instant-book approvals and system declines are not a response)
  response_rate         requests answered within 24 hours, as a percentage of requests that were answered or have waited
                        more than 24 hours (a request the guest withdrew while pending is left out)
  cleanliness complaint a review whose text complains about cleanliness (the word list below), or whose cleanliness
                        score is 1 or 2 out of 5
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta
from statistics import median
from typing import Any

SOURCE = "computed-from-events"
RESPONSE_WINDOW = timedelta(hours=24)

_COMPLAINT = re.compile(
    r"\b(?:dirty|filthy|unclean|unsanitary|grimy|grubby|messy|stain(?:s|ed)?|dusty|smelly|stink(?:s|y)?|musty|moldy|mouldy"
    r"|mildew|cockroach(?:es)?|roach(?:es)?|bed\s?bugs?|bugs|ants|greasy|sticky|hair\s+(?:in|on|everywhere))\b"
    r"|\b(?:not|n't|never|wasn't|isn't|weren't)\s+(?:very\s+|too\s+|that\s+|really\s+)?clean\b",
    re.I,
)
_NEGATED = re.compile(r"(?:\bnot|\bnever|\bno|n't)\s+(?:very\s+|at\s+all\s+|that\s+)?$", re.I)


def complaint_in(text: str | None) -> bool:
    """True when the review text complains about cleanliness. "Not dirty" and "very clean" are not complaints."""
    if not isinstance(text, str):
        return False
    for match in _COMPLAINT.finditer(text):
        if match.group(0).lower().endswith("clean"):
            return True
        if not _NEGATED.search(text[max(0, match.start() - 14):match.start()]):
            return True
    return False


def low_cleanliness_score(categories: Any) -> bool:
    """True when the guest scored the cleanliness category 1 or 2 out of 5."""
    score = categories.get("cleanliness") if isinstance(categories, dict) else None
    return type(score) is int and score <= 2


def _minutes(start: datetime, end: datetime) -> float:
    return (end - start).total_seconds() / 60


def host_signals(reservations: list[dict[str, Any]], now: datetime) -> dict[str, Any]:
    """Cancellation and response figures for one host, from that host's stored reservation facts."""
    stays = [r for r in reservations if r.get("decision") == "APPROVED"]
    cancelled = [r for r in stays if r.get("cancelled_by") == "host" and r.get("previous_status") == "CONFIRMED"]
    answered, waiting = [], 0
    for r in reservations:
        requested, decided = r.get("requested_at"), r.get("decided_at")
        by_hand = r.get("decision") == "DECLINED" and r.get("reason_code") == "HOST_DECLINED" or (
            r.get("decision") == "APPROVED" and r.get("instant_book") is False)
        if by_hand and requested and decided and decided >= requested:
            answered.append(_minutes(requested, decided))
        elif not r.get("decision") and requested and now - requested > RESPONSE_WINDOW:
            if not (r.get("cancelled_by") == "guest" and r.get("previous_status") == "PENDING"):
                waiting += 1
    quick = sum(1 for minutes in answered if minutes <= RESPONSE_WINDOW.total_seconds() / 60)
    observed = len(answered) + waiting
    return {
        "host_stay_count": len(stays),
        "host_cancel_rate": round(len(cancelled) / len(stays), 4) if stays else 0.0,
        "response_sample_count": observed,
        "response_rate": round(100 * quick / observed, 2) if observed else 100.0,
        "response_time": int(round(median(answered))) if answered else 0,
    }


def review_signals(reviews: list[dict[str, Any]]) -> dict[str, Any]:
    complaints = sum(1 for review in reviews if review.get("complaint") is True)
    return {
        "cleanliness_review_count": len(reviews),
        "cleanliness_complaint_rate": round(complaints / len(reviews), 4) if reviews else 0.0,
    }


def compute_features(property_id: str, host_id: str, reservations: list[dict[str, Any]],
                     reviews: list[dict[str, Any]], now: datetime) -> dict[str, Any]:
    return {
        "property_id": property_id,
        "host_id": host_id,
        **host_signals(reservations, now),
        **review_signals(reviews),
        "source": SOURCE,
        "computed_at": now,
    }
