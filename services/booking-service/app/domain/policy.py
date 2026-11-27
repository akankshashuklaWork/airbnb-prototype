"""Cancellation rules (BR-03), in ONE place so changing the rule is a one-line edit (REQ-BOOK-09, the live-change drill).

* A guest may cancel a PENDING reservation at any time.
* A guest may cancel a CONFIRMED one until CANCELLATION_WINDOW_HOURS before check-in.
* A host may cancel a CONFIRMED one at any time, but must give a reason.

"Before check-in" is measured to the START of the check-in day, 00:00 UTC (the API stores dates, not times).
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

CANCELLATION_WINDOW_HOURS = 48  # change this number and the rule changes everywhere, with no other edit


def hours_until_check_in(check_in: date, now: datetime) -> float:
    start = datetime(check_in.year, check_in.month, check_in.day, tzinfo=UTC)
    return (start - now).total_seconds() / 3600


def guest_may_cancel_confirmed(check_in: date, now: datetime) -> bool:
    """At least CANCELLATION_WINDOW_HOURS left (exactly the window is still allowed)."""
    return now <= datetime(check_in.year, check_in.month, check_in.day, tzinfo=UTC) - timedelta(
        hours=CANCELLATION_WINDOW_HOURS
    )
