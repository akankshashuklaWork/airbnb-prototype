"""US-34 part 1 tests: ActionGuard and output validation (REQ-AI-16/17, ADR-010). Pure library, no Docker.

ADR-010 says the harness gets the heaviest unit tests: a bug here affects every agent, so each rule has its own case.
"""
from __future__ import annotations

import pytest
from app.harness.guard import ALLOWED, FORBIDDEN, ActionGuard, ActionNotPermitted
from app.harness.validation import InvalidOutput, check_output
from event_contracts import sample_envelope

POOL = {"property-1", "property-2", "property-3"}
TASK = {"task_id": "task-abc", "trace_id": "trace-abcd1234", "pool_id": "pool-1"}


def msg(event_type, **payload):
    env = sample_envelope(event_type, trace_id=TASK["trace_id"])
    if event_type in {"debate.round.2.response", "debate.round.2.vote"}:
        payload.setdefault("evidence_refs", ["opinion-1"])
    if event_type == "debate.round.2.response":
        payload.setdefault("answer", "supported by the stored opinion")
    env["payload"] = {**env["payload"], "task_id": TASK["task_id"], **payload}
    return env


def opinion(**over):
    base = {"agent": "matcher", "pool_id": "pool-1", "top1": "property-2", "confidence": 0.8, "reasons": ["cheap"],
            "ranking": [
                {"property_id": "property-2", "score": 0.9,
                 "factors": {"price_fit": 0.315, "amenity_fit": 0.36, "rating_fit": 0.225}},
                {"property_id": "property-1", "score": 0.4,
                 "factors": {"price_fit": 0.14, "amenity_fit": 0.16, "rating_fit": 0.1}},
            ]}
    return msg("debate.round.0.opinion", **{**base, **over})


def check(env, agent="matcher"):
    check_output(env, task=TASK, pool_ids=POOL, agent=agent)


def codes(env, agent="matcher"):
    with pytest.raises(InvalidOutput) as e:
        check(env, agent)
    return e.value.codes


# ------------------------------------------------------------------ good messages pass
def test_good_messages_of_every_checked_kind_pass():
    check(opinion())
    check(msg("debate.round.2.vote", agent="risk", vote="SWITCH", chosen_property_id="property-1", reason="unsafe"), "risk")
    check(msg("debate.round.2.vote", agent="risk", vote="ABSTAIN", reason="low confidence"), "risk")
    check(msg("debate.round.2.response", agent="risk", challenge_id="challenge-1"), "risk")
    check(msg("debate.round.1.challenge", subject_property_id="property-1", rival_property_id="property-2", question="why?"))
    check(msg("ai.results.final", recommended_property_id="property-1", runner_up_property_id="property-2", confidence=0.7))
    check(msg("ai.results.final", outcome="NO_MATCH"))


# ------------------------------------------------------------------ opinion rules, one case each
@pytest.mark.parametrize("over, code", [
    ({"top1": "property-9", "ranking": [{"property_id": "property-9", "score": 0.9}]}, "UNKNOWN_PROPERTY"),
    ({"ranking": [{"property_id": "property-2", "score": 0.9}, {"property_id": "property-7", "score": 0.1}]},
     "UNKNOWN_PROPERTY"),
    ({"ranking": [{"property_id": "property-2", "score": 1.4}]}, "SCORE_RANGE"),
    ({"ranking": [{"property_id": "property-2", "score": -0.1}]}, "SCORE_RANGE"),
    ({"ranking": [{"property_id": "property-1", "score": 0.4}, {"property_id": "property-2", "score": 0.9}]},
     "RANKING_UNSORTED"),
    ({"ranking": []}, "RANKING_EMPTY"),
    ({"ranking": ["property-2"]}, "RANKING_EMPTY"),
    ({"top1": "property-1"}, "TOP1_MISMATCH"),
    ({"confidence": 1.5}, "PAYLOAD_INVALID"),
    ({"reasons": []}, "REASONS_EMPTY"),
    ({"reasons": ["  "]}, "REASONS_EMPTY"),
    ({"pool_id": "pool-other"}, "POOL_MISMATCH"),
    ({"reflection": {"cycles": 2}}, "REFLECTION_LIMIT"),
    ({"agent": "risk"}, "AGENT_MISMATCH"),
    ({"task_id": "task-other"}, "TASK_MISMATCH"),
])
def test_each_opinion_rule_rejects_with_its_own_code(over, code):
    assert code in codes(opinion(**over))


def test_an_opinion_from_another_trace_is_rejected():
    env = opinion()
    env["trace_id"] = "trace-someone-else"
    assert "TRACE_MISMATCH" in codes(env)


def test_every_violation_is_reported_at_once():
    found = codes(opinion(top1="property-9", reasons=[], ranking=[{"property_id": "property-9", "score": 2}]))
    assert {"UNKNOWN_PROPERTY", "SCORE_RANGE", "REASONS_EMPTY"} <= set(found)


def test_a_message_that_breaks_the_contract_is_rejected_before_any_meaning_check():
    env = opinion()
    del env["payload"]["top1"]
    assert codes(env) == ["PAYLOAD_INVALID"]
    assert len(codes({"event_type": "nonsense"})) == 1


# ------------------------------------------------------------------ vote, challenge, final
@pytest.mark.parametrize("env, code", [
    (msg("debate.round.2.vote", agent="matcher", vote="SWITCH", reason="x"), "SWITCH_WITHOUT_CHOICE"),
    (msg("debate.round.2.vote", agent="matcher", vote="SWITCH", chosen_property_id="property-9", reason="x"),
     "UNKNOWN_PROPERTY"),
    (msg("debate.round.2.vote", agent="matcher", vote="KEEP", reason=" "), "REASON_EMPTY"),
    (msg("debate.round.2.vote", agent="matcher", vote="KEEP", reason="ok", evidence_refs=[]), "EVIDENCE_REFS"),
    (msg("debate.round.2.response", agent="matcher", challenge_id="challenge-1", answer=" "), "ANSWER_EMPTY"),
    (msg("debate.round.2.response", agent="matcher", challenge_id="challenge-1", evidence_refs=[]), "EVIDENCE_REFS"),
    (msg("debate.round.1.challenge", subject_property_id="property-9", question="why?"), "UNKNOWN_PROPERTY"),
    (msg("debate.round.1.challenge", subject_property_id="property-1", rival_property_id="property-9", question="q"),
     "UNKNOWN_PROPERTY"),
    (msg("debate.round.1.challenge", subject_property_id="property-1", question=" "), "QUESTION_EMPTY"),
    (msg("ai.results.final", recommended_property_id="property-9"), "UNKNOWN_PROPERTY"),
    (msg("ai.results.final", outcome="NO_MATCH", recommended_property_id="property-1"), "OUTCOME_MISMATCH"),
    (msg("ai.results.final", outcome="CONSENSUS"), "OUTCOME_MISMATCH"),
    (msg("ai.results.final", recommended_property_id="property-1", confidence=2), "PAYLOAD_INVALID"),
])
def test_vote_challenge_and_final_rules(env, code):
    assert code in codes(env)


# ------------------------------------------------------------------ ActionGuard
def test_the_booking_and_messaging_actions_are_on_no_agents_list():
    assert not any(FORBIDDEN & allowed for allowed in ALLOWED.values())


@pytest.mark.parametrize("agent", sorted(ALLOWED))
@pytest.mark.parametrize("action", sorted(FORBIDDEN))
def test_every_agent_is_refused_every_forbidden_action_and_it_is_logged(agent, action):
    log = []
    with pytest.raises(ActionNotPermitted, match="forbidden for every agent"):
        ActionGuard(agent, lambda **kw: log.append(kw)).check(action)
    assert log == [{"agent": agent, "action": action, "status": "ACTION_REFUSED"}]


def test_an_agent_can_do_its_own_things_and_nothing_else():
    ActionGuard("matcher").check("read_pool")
    ActionGuard("matcher").publish("debate.round.0")
    ActionGuard("matcher").check("read_debate_messages")
    ActionGuard("chair").check("write_plan")
    refused = [("matcher", "write_plan"), ("matcher", "publish:ai.results"), ("auditor", "publish:debate.round.0"),
               ("risk", "read_availability"), ("parser", "publish:debate.round.1")]
    for agent, action in refused:
        with pytest.raises(ActionNotPermitted, match="not on its allow-list"):
            ActionGuard(agent).check(action)


def test_an_unknown_agent_can_do_nothing():
    with pytest.raises(ActionNotPermitted):
        ActionGuard("intruder").check("read_pool")
