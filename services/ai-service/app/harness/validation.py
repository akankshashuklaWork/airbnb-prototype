"""Output validation (REQ-AI-17): the contract check, plus checks only the harness can make because it knows the task.

An agent's message is accepted only if it is a valid envelope AND belongs to this task AND only talks about properties in
this task's pool snapshot. Any violation rejects the whole message; the caller logs it and the chair treats the agent as
missing. All violations are reported at once so a bad agent can be debugged from one log line.
"""
from __future__ import annotations

from math import isclose
from typing import Any

from event_contracts import EnvelopeError, get_registry, validate_envelope

from ..agents.grounding import check_facts, check_grounded


class InvalidOutput(Exception):
    def __init__(self, violations: list[tuple[str, str]]):
        super().__init__("; ".join(f"{code}: {text}" for code, text in violations))
        self.violations = violations

    @property
    def codes(self) -> list[str]:
        return [code for code, _ in self.violations]


def _in_unit(x: Any) -> bool:
    return isinstance(x, int | float) and not isinstance(x, bool) and 0 <= x <= 1


def _blank(x: Any) -> bool:
    return not isinstance(x, str) or not x.strip()


def check_output(envelope: dict[str, Any], *, task: dict[str, Any], pool_ids: set[str], agent: str) -> None:
    """Raise InvalidOutput listing every problem; return None if the message is good."""
    try:
        validate_envelope(envelope, get_registry().topic_for_event_type(envelope.get("event_type", "")) or "")
    except EnvelopeError as exc:  # no point checking meaning in a message that is not even well formed
        raise InvalidOutput([(exc.code, exc.message)]) from exc
    bad: list[tuple[str, str]] = []
    p, et = envelope["payload"], envelope["event_type"]
    if envelope["trace_id"] != task["trace_id"]:
        bad.append(("TRACE_MISMATCH", "trace_id is not this task's"))
    if p.get("task_id") != task["task_id"]:
        bad.append(("TASK_MISMATCH", "payload.task_id is not this task"))
    if "agent" in p and p["agent"] != agent:
        bad.append(("AGENT_MISMATCH", f"message says it is from {p['agent']}, not {agent}"))

    def known(pid: Any, label: str) -> None:
        if pid not in pool_ids:
            bad.append(("UNKNOWN_PROPERTY", f"{label} {pid!r} is not in the pool snapshot"))

    if et == "debate.round.0.opinion":
        ranking = p["ranking"]
        scores = [r.get("score") for r in ranking if isinstance(r, dict)]
        if not ranking or len(scores) != len(ranking):
            bad.append(("RANKING_EMPTY", "ranking must be a non-empty list of {property_id, score}"))
        else:
            if len(ranking) > 10:
                bad.append(("RANKING_TOO_LARGE", "ranking must contain at most 10 properties"))
            for r in ranking:
                known(r.get("property_id"), "ranked property")
                factors = r.get("factors")
                if not isinstance(factors, dict) or not factors:
                    bad.append(("FACTORS_EMPTY", "every ranked property must include named score factors"))
                elif not all(_in_unit(value) for value in factors.values()):
                    bad.append(("FACTOR_RANGE", "every score factor must be between 0 and 1"))
                elif _in_unit(r.get("score")) and not isclose(
                    sum(factors.values()), r["score"], rel_tol=0, abs_tol=0.000001
                ):
                    bad.append(("FACTOR_SUM", "score factors must sum to the ranking score"))
            if not all(_in_unit(s) for s in scores):
                bad.append(("SCORE_RANGE", "every score must be between 0 and 1"))
            elif scores != sorted(scores, reverse=True):
                bad.append(("RANKING_UNSORTED", "ranking must be sorted by score, best first"))
            if p["top1"] != ranking[0].get("property_id"):
                bad.append(("TOP1_MISMATCH", "top1 must be the first ranked property"))
        known(p["top1"], "top1")
        if not _in_unit(p["confidence"]):
            bad.append(("CONFIDENCE_RANGE", "confidence must be between 0 and 1"))
        if not p["reasons"] or any(_blank(r) for r in p["reasons"]):
            bad.append(("REASONS_EMPTY", "reasons must be a non-empty list of non-blank text"))
        if task.get("pool_id") and p["pool_id"] != task["pool_id"]:
            bad.append(("POOL_MISMATCH", "pool_id is not this task's pool"))
        if p["reflection"].get("cycles", 0) > 1:
            bad.append(("REFLECTION_LIMIT", "at most one reflection cycle is allowed"))
    elif et == "debate.round.2.response":
        if _blank(p["answer"]):
            bad.append(("ANSWER_EMPTY", "a response needs non-blank text"))
        refs = p["evidence_refs"]
        if not refs or any(_blank(ref) for ref in refs):
            bad.append(("EVIDENCE_REFS", "a response needs stored message references"))
    elif et == "debate.round.2.vote":
        if _blank(p["reason"]):
            bad.append(("REASON_EMPTY", "a vote needs a reason"))
        refs = p["evidence_refs"]
        if not refs or any(_blank(ref) for ref in refs):
            bad.append(("EVIDENCE_REFS", "a vote needs stored message references"))
        if p["vote"] == "SWITCH" and not p.get("chosen_property_id"):
            bad.append(("SWITCH_WITHOUT_CHOICE", "SWITCH must name chosen_property_id"))
        if p.get("chosen_property_id"):
            known(p["chosen_property_id"], "chosen property")
    elif et == "debate.round.1.challenge":
        known(p["subject_property_id"], "subject property")
        if p.get("rival_property_id"):
            known(p["rival_property_id"], "rival property")
        if _blank(p["question"]):
            bad.append(("QUESTION_EMPTY", "a challenge needs a question"))
    elif et == "ai.results.final":
        rec, outcome = p.get("recommended_property_id"), p["outcome"]
        if (rec is None) != (outcome == "NO_MATCH"):
            bad.append(("OUTCOME_MISMATCH", "recommended_property_id is null exactly when the outcome is NO_MATCH"))
        if rec is not None:
            known(rec, "recommended property")
        if p.get("runner_up_property_id"):
            known(p["runner_up_property_id"], "runner-up")
        if not _in_unit(p["confidence"]):
            bad.append(("CONFIDENCE_RANGE", "confidence must be between 0 and 1"))
        inputs = p.get("decision_inputs")
        if inputs is not None:
            available = inputs.get("available_property_ids")
            if not isinstance(available, list):
                bad.append(("DECISION_INPUTS", "decision_inputs.available_property_ids must be a list"))
            else:
                for pid in available:
                    known(pid, "available property")
            if task.get("pool_id") and inputs.get("pool_id") != task["pool_id"]:
                bad.append(("POOL_MISMATCH", "decision_inputs.pool_id is not this task's pool"))
    elif et == "ai.results.explained":
        method = p["generated_by"].get("method") if isinstance(p["generated_by"], dict) else None
        if method not in ("llm", "template"):
            bad.append(("GENERATED_BY", "generated_by.method must be llm or template"))
        elif method == "llm" and _blank(p["generated_by"].get("model")):
            bad.append(("GENERATED_BY", "an llm explanation must name its model"))
        shape = check_facts(p["evidence_facts"])
        bad.extend(("EVIDENCE_FACTS", problem) for problem in shape)
        if not shape:
            bad.extend(("UNGROUNDED", problem) for problem in check_grounded(p["explanation_text"], p["evidence_facts"]))
    if bad:
        raise InvalidOutput(bad)
