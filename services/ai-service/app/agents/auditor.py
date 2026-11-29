from __future__ import annotations

from typing import Any

from platform_kit import PermanentError

from ..harness.runner import Context, Output
from .evidence import DebateEvidenceReader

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
        refs = challenge.get("evidence_refs")
        if not isinstance(refs, list) or not refs:
            raise PermanentError("audit challenge has no evidence references")
        ctx.guard.check("read_debate_messages")
        messages = self.evidence.get_messages(challenge["task_id"], envelope["trace_id"], refs)
        opinions = {
            row["payload"]["agent"]: row["payload"]
            for row in messages
            if row.get("event_type") == "debate.round.0.opinion"
            and isinstance(row.get("payload"), dict)
            and row["payload"].get("agent") in {"matcher", "risk", "value"}
        }
        risk = opinions.get("risk")
        leader = challenge.get("subject_property_id")
        rival = challenge.get("rival_property_id")
        if not isinstance(leader, str) or not leader or rival is not None and (
            not isinstance(rival, str) or not rival or rival == leader
        ):
            raise PermanentError("audit challenge must identify a leader and a distinct optional rival")
        findings = []
        leader_safety = rival_safety = None
        score_gap = None
        if risk is not None:
            risk_rows = {
                row["property_id"]: row
                for row in risk.get("ranking", [])
                if isinstance(row, dict) and isinstance(row.get("property_id"), str)
            }
            leader_safety = self._score(risk_rows.get(leader))
            rival_safety = self._score(risk_rows.get(rival)) if rival else None
            for property_id, row in risk_rows.items():
                factors = row.get("factors") if isinstance(row.get("factors"), dict) else {}
                flags = row.get("flags") if isinstance(row.get("flags"), list) else []
                for signal in row.get("signals", []):
                    if not isinstance(signal, dict) or signal.get("status") != "INSUFFICIENT_DATA":
                        continue
                    name = signal.get("name")
                    if isinstance(name, str) and (name in flags or factors.get(name, 0) != 0):
                        findings.append({
                            "rule": "insufficient_data_is_not_negative_evidence",
                            "property_id": property_id,
                            "signal": name,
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
                        "property_id": rival,
                        "leader": leader,
                    })
        insufficient_data_findings = any(
            finding["rule"] == "insufficient_data_is_not_negative_evidence"
            for finding in findings
        )
        safer_alternative_findings = any(
            finding["rule"] == "near_tied_safer_alternative_is_not_ignored"
            for finding in findings
        )
        if risk is None or leader_safety is None or rival is not None and rival_safety is None:
            vote, choice = "ABSTAIN", None
            reason = "Abstained because the stored risk evidence does not cover both challenged properties."
        elif insufficient_data_findings:
            vote, choice = "ABSTAIN", None
            reason = "Abstained because an insufficient-data signal was used as negative evidence."
        elif safer_alternative_findings:
            vote, choice = "SWITCH", rival
            reason = f"Switched to {rival} because the fairness audit found a supported issue."
        else:
            vote, choice = "KEEP", leader
            reason = f"Kept {leader}; neither fairness rule found a supported issue."
        evidence_refs = list(refs)
        response = Output("debate.round.2.response", {
            "round": 2,
            "challenge_id": challenge["challenge_id"],
            "agent": self.name,
            "answer": reason,
            "evidence_refs": evidence_refs,
            "factors_considered": {
                "findings": findings,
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
