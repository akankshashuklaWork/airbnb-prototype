"""AI dashboard numbers (REQ-ANL-07) from the stored debate. Pure functions, no database.

Definitions (also in docs/project-progress.md):
- agent_timeline: for each (agent, kind of message), how many were sent and how many seconds after the request
  (`ai.requests.created`) the median and the slowest arrived. Messages of a task whose request is not stored are left out.
- disagreement_size: over the DISAGREEMENT challenges, the average number of different first choices among the agents and
  the average disagreement score.
- challenge_count / votes: counts of challenge messages and of KEEP / SWITCH / ABSTAIN votes.
- dissent_rate: share of final results that list at least one dissent.
- approval_categories: guest decisions, and the reason category of the rejections.
- precision_at_10 / recall_at_10: read from the latest evaluation run, null when none exists.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median
from typing import Any

from ..store.mongo import to_datetime

VOTES = ("KEEP", "SWITCH", "ABSTAIN")
DECISIONS = ("APPROVED_AS_IS", "EDITED", "REJECTED")


def _agent(m: dict[str, Any]) -> str:
    """Who sent it, as a label that is safe to show to any signed-in user: never a guest's id (approvals carry one)."""
    producer = str(m.get("producer", ""))
    if (m.get("payload") or {}).get("agent"):
        return m["payload"]["agent"]
    if producer.startswith("agent-"):
        return producer.removeprefix("agent-")
    return "guest" if m["event_type"] == "ai.results.approval" else "system"


def summarize_ai(
    messages: list[dict[str, Any]], approvals: list[dict[str, Any]], run: dict[str, Any] | None, days: int
) -> dict[str, Any]:
    started = {m["task_id"]: to_datetime(m["timestamp"]) for m in messages if m["event_type"] == "ai.requests.created"}
    seconds: dict[tuple[str, str], list[float]] = defaultdict(list)
    for m in messages:
        if m["event_type"] != "ai.requests.created" and m["task_id"] in started:
            after = to_datetime(m["timestamp"]) - started[m["task_id"]]
            seconds[(_agent(m), m["event_type"])].append(after.total_seconds())
    by_type = defaultdict(list)
    for m in messages:
        by_type[m["event_type"]].append(m.get("payload") or {})
    challenges = by_type["debate.round.1.challenge"]
    disputes = [c["disagreement"] for c in challenges if c.get("kind") == "DISAGREEMENT" and c.get("disagreement")]
    finals = by_type["ai.results.final"]
    votes = Counter(v.get("vote") for v in by_type["debate.round.2.vote"])
    decisions = Counter(a["decision"] for a in approvals)
    return {
        "window_days": days,
        "agent_timeline": [
            {
                "agent": a,
                "event_type": et,
                "n": len(s),
                "median_seconds": round(median(s), 3),
                "max_seconds": round(max(s), 3),
            }
            for (a, et), s in sorted(seconds.items())
        ],
        "disagreement_size": {
            "challenged_debates": len(disputes),
            "avg_distinct_top1": round(
                sum(len(set(d.get("top1_by_agent", {}).values())) for d in disputes) / len(disputes), 3
            )
            if disputes
            else None,
            "avg_score": round(sum(d.get("score", 0) for d in disputes) / len(disputes), 3) if disputes else None,
        },
        "challenge_count": len(challenges),
        "votes": {v: votes[v] for v in VOTES},
        "dissent_rate": round(sum(1 for f in finals if f.get("dissent")) / len(finals), 4) if finals else None,
        "precision_at_10": run.get("precision_at_10") if run else None,
        "recall_at_10": run.get("recall_at_10") if run else None,
        "approval_categories": {
            "decisions": {d: decisions[d] for d in DECISIONS},
            "rejection_reasons": dict(
                Counter((a.get("fields") or {}).get("reason_category") for a in approvals if a["decision"] == "REJECTED")
            ),
        },
    }
