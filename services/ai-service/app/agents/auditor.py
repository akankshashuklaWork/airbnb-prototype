from __future__ import annotations

from typing import Any

from platform_kit import PermanentError

from ..harness.runner import Context, Output
from .evidence import DebateEvidenceReader
from .fairness import assess_fairness, candidate_meets_request

NEAR_TIE_SCORE_GAP = 0.05
MATERIAL_SAFETY_GAP = 0.2


class AuditorAgent:
    name = "auditor"
    input_events = frozenset({"debate.round.1.challenge"})

    def __init__(self, evidence: DebateEvidenceReader):
        self.evidence = evidence

    def handle(self, envelope: dict[str, Any], ctx: Context) -> list[Output]:
        challenge = envelope["payload"]
        if challenge.get("to_agent") != self.name:
            return []
        if envelope.get("actor_id") != "agent-chair":
            raise PermanentError("audit challenge actor_id must be agent-chair")
        refs = challenge.get("evidence_refs")
        if not isinstance(refs, list) or not refs:
            raise PermanentError("audit challenge has no evidence references")
        ctx.guard.check("read_debate_messages")
        messages = self.evidence.get_messages(challenge["task_id"], envelope["trace_id"], refs)
        opinions = {}
        for row in messages:
            if (
                row.get("event_type") != "debate.round.0.opinion"
                or not isinstance(row.get("payload"), dict)
            ):
                continue
            agent = row["payload"].get("agent")
            if agent not in {"matcher", "risk", "value"}:
                continue
            if agent in opinions:
                raise PermanentError(f"duplicate stored round-zero opinion from {agent}")
            opinions[agent] = row["payload"]
        risk = opinions.get("risk")
        leader = challenge.get("subject_property_id")
        rival = challenge.get("rival_property_id")
        if not isinstance(leader, str) or not leader or rival is not None and (
            not isinstance(rival, str) or not rival or rival == leader
        ):
            raise PermanentError("audit challenge must identify a leader and a distinct optional rival")
        fairness = assess_fairness(challenge, opinions)
        findings = list(fairness["findings"])
        leader_safety = rival_safety = None
        score_gap = None
        risk_rows = {}
        if risk is not None:
            risk_ranking = risk.get("ranking")
            if not isinstance(risk_ranking, list):
                raise PermanentError("risk opinion has no ranking")
            for row in risk_ranking:
                if not isinstance(row, dict) or not isinstance(row.get("property_id"), str):
                    raise PermanentError("risk opinion contains an invalid ranking row")
                property_id = row["property_id"]
                if property_id in risk_rows:
                    raise PermanentError(f"risk opinion contains duplicate property {property_id}")
                risk_rows[property_id] = row
            leader_safety = self._score(risk_rows.get(leader))
            rival_safety = self._score(risk_rows.get(rival)) if rival else None
            for property_id, row in risk_rows.items():
                factors, flags, signals = row.get("factors"), row.get("flags"), row.get("signals")
                if (
                    not isinstance(factors, dict)
                    or not isinstance(flags, list)
                    or any(not isinstance(flag, str) for flag in flags)
                    or not isinstance(signals, list)
                ):
                    raise PermanentError(f"risk opinion has malformed signal evidence for {property_id}")
                for signal in signals:
                    if not isinstance(signal, dict):
                        raise PermanentError(f"risk opinion has an invalid signal for {property_id}")
                    if signal.get("status") != "INSUFFICIENT_DATA":
                        continue
                    name = signal.get("name")
                    if isinstance(name, str) and (name in flags or factors.get(name, 0) != 0):
                        findings.append({
                            "rule": "insufficient_data_is_not_negative_evidence",
                            "verdict": "unfair",
                            "property_id": property_id,
                            "signal": name,
                            "evidence": signal.get("evidence", ""),
                        })
            consolidated = {
                row["property_id"]: row["avg_score"]
                for row in challenge.get("consolidated_ranking", [])
                if isinstance(row, dict)
                and isinstance(row.get("property_id"), str)
                and isinstance(row.get("avg_score"), int | float)
                and not isinstance(row.get("avg_score"), bool)
            }
            if rival is not None and leader in consolidated and rival in consolidated:
                score_gap = abs(consolidated[leader] - consolidated[rival])
                if (
                    score_gap <= NEAR_TIE_SCORE_GAP
                    and leader_safety is not None
                    and rival_safety is not None
                    and rival_safety - leader_safety >= MATERIAL_SAFETY_GAP
                ):
                    findings.append({
                        "rule": "near_tied_safer_alternative_is_not_ignored",
                        "verdict": "unfair",
                        "property_id": rival,
                        "leader": leader,
                        "evidence": {
                            "consolidated_score_gap": score_gap,
                            "leader_safety": leader_safety,
                            "rival_safety": rival_safety,
                        },
                    })
        verdicts = {finding.get("verdict") for finding in findings}
        verdict = "unfair" if "unfair" in verdicts else "inconclusive" if "inconclusive" in verdicts else "acceptable"
        suggested = fairness.get("suggested_property_id")
        if suggested is None and any(
            finding.get("rule") == "near_tied_safer_alternative_is_not_ignored"
            for finding in findings
        ):
            suggested = rival
        evidence_missing = (
            risk is None
            or leader_safety is None
            or rival is not None and rival_safety is None
        )
        if evidence_missing or verdict == "inconclusive":
            vote, choice = "ABSTAIN", None
            reason = "Abstained because the available fairness or safety evidence is inconclusive."
        elif verdict == "unfair" and (
            not isinstance(suggested, str)
            or suggested == leader
            or not candidate_meets_request(challenge, suggested)
            or risk_rows.get(suggested) is None
            or self._score(risk_rows.get(suggested)) is None
            or self._score(risk_rows.get(suggested)) < 0.5
        ):
            vote, choice = "ABSTAIN", None
            reason = "Abstained because the objection does not identify a safe, eligible alternative."
        elif verdict == "unfair":
            vote, choice = "SWITCH", suggested
            reason = f"Switched to {suggested} because stored evidence supports a fairness objection."
        else:
            vote, choice = "KEEP", leader
            reason = f"Kept {leader}; the evidence supports an acceptable fairness result."
        evidence_refs = list(refs)
        response = Output("debate.round.2.response", {
            "round": 2,
            "challenge_id": challenge["challenge_id"],
            "agent": self.name,
            "answer": reason,
            "evidence_refs": evidence_refs,
            "factors_considered": {
                "fairness_verdict": verdict,
                "findings": findings,
                "checks": fairness["checks"],
                "leader_safety": leader_safety,
                "rival_safety": rival_safety,
                "consolidated_score_gap": score_gap,
            },
        })
        ballot = Output("debate.round.2.vote", {
            "round": 2,
            "agent": self.name,
            "vote": vote,
            "chosen_property_id": choice,
            "reason": reason,
            "evidence_refs": evidence_refs,
        })
        return [response, ballot]

    @staticmethod
    def _score(row: dict[str, Any] | None) -> float | None:
        if row is None:
            return None
        value = row.get("score")
        if not isinstance(value, int | float) or isinstance(value, bool) or not 0 <= value <= 1:
            return None
        return float(value)
