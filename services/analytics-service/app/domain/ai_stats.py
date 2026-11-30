from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median
from typing import Any

from ..store.mongo import to_datetime

VOTES = ("KEEP", "SWITCH", "ABSTAIN")
DECISIONS = ("APPROVED_AS_IS", "EDITED", "REJECTED")


def _agent(m: dict[str, Any]) -> str:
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
    # One disagreement per debate: the chair can send several DISAGREEMENT challenges in one debate (one per challenged
    # agent), and counting each record would report more disputed debates than there are debates.
    disputed: dict[str, dict[str, Any]] = {}
    for m in messages:
        payload = m.get("payload") or {}
        is_dispute = payload.get("kind") == "DISAGREEMENT" and payload.get("disagreement")
        if m["event_type"] == "debate.round.1.challenge" and is_dispute:
            disputed.setdefault(m["task_id"], payload["disagreement"])
    disputes = list(disputed.values())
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
