from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

from app.harness.fault_check import evaluate, latency_seconds, step_lines

CREATED = datetime(2027, 1, 1, 12, 0, tzinfo=UTC)
TRACE = "trace-us39-0001"


def task(seconds=16.5, state="AWAITING_APPROVAL"):
    history = [{"state": "WAITING", "at": "2027-01-01T12:00:00.000Z"}]
    if state == "AWAITING_APPROVAL":
        decided = CREATED + timedelta(seconds=seconds)
        history.append({"state": "AWAITING_APPROVAL", "at": decided.isoformat(timespec="milliseconds")})
    return {
        "task_id": "task-us39", "trace_id": TRACE, "state": state,
        "created_datetime": CREATED, "state_history": history,
    }


def final(missing=(), outcome="PARTIAL", confidence=0.4, recommended="p1"):
    agents = list(missing)
    limitations = [f"No response or vote was received from {agent}." for agent in agents]
    if agents:
        limitations.append(f"The recommendation is partial because these agents were missing: {', '.join(agents)}.")
    return {
        "outcome": outcome, "recommended_property_id": recommended, "confidence": confidence,
        "missing_agents": agents, "limitations": limitations,
    }


BASELINE = {"latency_seconds": 0.8, "recommended_property_id": "p1", "confidence": 0.6}
LOGGED = [{"event_type": "debate.round.0.opinion", "status": "LATE_DROPPED", "error": "took longer than 15s"}]


def test_latency_is_measured_from_creation_to_awaiting_approval():
    assert latency_seconds(task(16.5)) == 16.5
    assert latency_seconds(task(state="IN_DEBATE")) is None
    assert latency_seconds({**task(), "created_datetime": "2027-01-01T12:00:00Z"}) == 16.5


def test_step_lines_keep_only_this_trace(tmp_path):
    lines = [
        json.dumps({"trace_id": TRACE, "event_type": "debate.round.0.opinion", "status": "LATE_DROPPED"}),
        json.dumps({"trace_id": "trace-other-0001", "event_type": "debate.round.0.opinion", "status": "PUBLISHED"}),
        f"not json {TRACE}",
    ]
    (tmp_path / "agent-risk.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert [line["status"] for line in step_lines(tmp_path, "risk", TRACE)] == ["LATE_DROPPED"]
    assert step_lines(tmp_path, "matcher", TRACE) == []


def test_delayed_risk_scenario_passes_with_every_check():
    report = evaluate(
        "delayed_risk", "delay:risk:30", "risk", task(16.5), final(["risk"], confidence=0.3), [], LOGGED, BASELINE
    )
    assert report["passed"] is True
    assert all(report["checks"].values())
    assert report["compared_with_baseline"] == {
        "extra_latency_seconds": 15.7, "same_recommendation": True, "confidence_change": -0.3,
    }


def test_a_forced_deadlock_with_a_missing_agent_passes_the_outcome_check():
    report = evaluate(
        "delayed_risk", "delay:risk:30", "risk", task(16.5),
        final(["risk"], outcome="DEADLOCK_FORCED", confidence=0.3), [], LOGGED, BASELINE,
    )
    assert report["checks"]["outcome_partial"] is True
    assert report["passed"] is True


def test_baseline_scenario_requires_no_missing_agents():
    good = evaluate("baseline", None, None, task(0.8), final([], outcome="CONSENSUS"), [], [], None)
    bad = evaluate("baseline", None, None, task(0.8), final(["risk"]), [], [], None)
    assert good["passed"] is True and "compared_with_baseline" not in good
    assert bad["passed"] is False and bad["checks"]["no_missing_agents"] is False


def test_each_failed_requirement_is_reported():
    stored = [{"event_type": "debate.round.0.opinion", "producer": "agent-matcher"}]
    report = evaluate(
        "invalid_matcher", "invalid:matcher", "matcher", task(75.0),
        final(["matcher", "risk"], outcome="NO_MATCH"), stored, LOGGED, BASELINE,
    )
    assert report["passed"] is False
    assert {name for name, ok in report["checks"].items() if not ok} == {
        "within_60_seconds",
        "missing_only_the_faulty_agent",
        "outcome_partial",
        "limitation_names_the_agent",
        "harness_logged_the_fault",
        "faulty_opinion_never_stored",
    }


def test_unfinished_scenario_fails():
    report = evaluate("delayed_risk", "delay:risk:30", "risk", task(state="IN_DEBATE"), None, [], [], BASELINE)
    assert report["passed"] is False
    assert report["checks"]["finished_awaiting_approval"] is False
    assert "compared_with_baseline" not in report
