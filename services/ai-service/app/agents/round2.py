from __future__ import annotations

from typing import Any

from platform_kit import PermanentError

from ..harness.runner import Context, Output
from .evidence import DebateEvidenceReader


def respond_and_vote(
    agent: str,
    envelope: dict[str, Any],
    ctx: Context,
    evidence: DebateEvidenceReader,
) -> list[Output]:
    challenge = envelope["payload"]
    if challenge.get("to_agent") != agent:
        return []
    message_ids = challenge.get("evidence_refs")
    if not isinstance(message_ids, list) or not message_ids:
        raise PermanentError("challenge has no opinion evidence references")
    ctx.guard.check("read_debate_messages")
    rows = evidence.get_messages(challenge["task_id"], envelope["trace_id"], message_ids)
    opinions = {
        row["payload"]["agent"]: row["payload"]
        for row in rows
        if row.get("event_type") == "debate.round.0.opinion"
        and isinstance(row.get("payload"), dict)
        and row["payload"].get("agent") in {"matcher", "risk", "value"}
    }
    opinion = opinions.get(agent)
    if opinion is None:
        raise PermanentError(f"challenge does not include {agent}'s round-zero opinion")
    leader = challenge.get("subject_property_id")
    rival = challenge.get("rival_property_id")
    if not isinstance(leader, str) or not leader or rival is not None and (
        not isinstance(rival, str) or not rival or rival == leader
    ):
        raise PermanentError("challenge must identify a leader and a distinct optional rival property")
    confidence = opinion.get("confidence")
    ranking = opinion.get("ranking")
    if not isinstance(confidence, int | float) or isinstance(confidence, bool) or not 0 <= confidence <= 1:
        raise PermanentError(f"{agent} opinion has an invalid confidence")
    if not isinstance(ranking, list):
        raise PermanentError(f"{agent} opinion has no ranking")
    scores = {
        entry["property_id"]: entry["score"]
        for entry in ranking
        if isinstance(entry, dict)
        and isinstance(entry.get("property_id"), str)
        and isinstance(entry.get("score"), int | float)
        and not isinstance(entry.get("score"), bool)
    }
    risk_opinion = opinions.get("risk")
    risk_scores = {
        entry["property_id"]: entry["score"]
        for entry in risk_opinion.get("ranking", [])
        if isinstance(entry, dict)
        and isinstance(entry.get("property_id"), str)
        and isinstance(entry.get("score"), int | float)
        and not isinstance(entry.get("score"), bool)
    } if risk_opinion else {}
    leader_safety = risk_scores.get(leader)
    rival_score = scores.get(rival) if rival else None
    best_score = max(scores.values(), default=None)
    refs = list(message_ids)
    if (
        confidence < 0.4
        or leader_safety is None
        or best_score is None
        or rival is not None and rival_score is None
    ):
        vote, choice = "ABSTAIN", None
        reason = "Abstained because confidence or stored decision evidence is insufficient."
    elif rival is not None and leader_safety < 0.5 and rival_score >= 0.8 * best_score:
        vote, choice = "SWITCH", rival
        reason = (
            f"Switched to {rival} because the leader's safety score is below 0.5 and "
            "this alternative scores at least 0.8 of the agent's best."
        )
    else:
        vote, choice = "KEEP", leader
        reason = f"Kept {leader} because the safety and score thresholds for switching were not both met."
    response = Output("debate.round.2.response", {
        "round": 2,
        "challenge_id": challenge["challenge_id"],
        "agent": agent,
        "answer": reason,
        "evidence_refs": refs,
        "factors_considered": {
            "confidence": confidence,
            "leader_safety": leader_safety,
            "rival_score": rival_score,
            "agent_best_score": best_score,
        },
    })
    ballot = Output("debate.round.2.vote", {
        "round": 2,
        "agent": agent,
        "vote": vote,
        "chosen_property_id": choice,
        "reason": reason,
        "evidence_refs": refs,
    })
    return [response, ballot]
