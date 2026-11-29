"""US-29: the explainer cites only stored evidence (REQ-AI-11: zero invented property ids or numbers in 50 explanations)."""
from __future__ import annotations

import random
from copy import deepcopy

import pytest
from app.agents.explainer import (
    ExplainerAgent,
    ExplanationWriterUnavailable,
    OllamaExplanationWriter,
    build_facts,
    template_text,
)
from app.agents.grounding import NUMBER, PROPERTY_ID, QUOTED, check_grounded, normal_number
from app.harness.guard import ActionGuard, ActionNotPermitted
from app.harness.runner import AgentRunner, Context
from app.harness.validation import InvalidOutput, check_output
from event_contracts import make_envelope
from platform_kit import PermanentError, TransientError
from platform_kit.steplog import StepLogger

TASK_ID = "task-us29"
TRACE_ID = "trace-us29-1234"
POOL_ID = "pool-us29"
TITLES = ["Garden loft", "Harbour view flat", "Loft 2", "St. Mark's cottage", "The “Blue” door house", "Casa Verde 7",
          "Maple Street studio", "Riverside cabin", "Old town room", "Sunset apartment"]
AMENITIES = ["wifi", "kitchen", "parking", "pool", "washer", "air_conditioning"]


class FakePools:
    def __init__(self, pool):
        self.pool = pool

    def get(self, pool_id):
        return deepcopy(self.pool) if pool_id == POOL_ID else None


class FakeHistory:
    def __init__(self, messages):
        self.messages = messages
        self.asked = []

    def task_messages(self, task_id, trace_id, event_types):
        self.asked.append((task_id, trace_id, tuple(event_types)))
        return [m for m in self.messages if m["event_type"] in event_types]


class FakeWriter:
    model = "fake-model"

    def __init__(self, reply=None, error=None):
        self.reply, self.error, self.seen = reply, error, None

    def write(self, facts):
        self.seen = facts
        if self.error:
            raise self.error
        return self.reply(facts) if callable(self.reply) else self.reply


class FakeLookup:
    def __init__(self, pool_ids):
        self.ids = pool_ids

    def task_by_trace(self, trace_id):
        if trace_id != TRACE_ID:
            return None
        return {"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID, "state": "AWAITING_APPROVAL"}

    def pool_ids(self, pool_id):
        return self.ids


class FakePublisher:
    def __init__(self):
        self.sent = []

    def publish(self, topic, envelope):
        self.sent.append((topic, envelope))


def scenario(seed: int):
    """A random but realistic pool, stored opinions and chair result. Property ids and titles are never repeated."""
    rng = random.Random(seed)
    count = rng.randint(3, 8)
    wanted = rng.sample(AMENITIES, rng.randint(0, 3))
    items = []
    for index in range(count):
        items.append({
            "property_id": f"property-{seed:03d}{index:02d}-{rng.randint(1000, 9999)}",
            "title": TITLES[(seed + index) % len(TITLES)] + ("" if index < len(TITLES) else f" {index}"),
            "city": rng.choice(["San Jose", "Santa Cruz", "Oakland", "St. Louis"]),
            "nightly_price": rng.choice([59, 80, 95.5, 120, 149.99, 210, 1200]),
            "rating": round(rng.uniform(3.0, 5.0), 1),
            "review_count": rng.randint(1, 400),
            "capacity": rng.randint(1, 10),
            "amenities": rng.sample(AMENITIES, rng.randint(0, 5)),
        })
    pool = {"pool_id": POOL_ID, "properties": items, "requirements": {
        "guests": rng.randint(1, 6), "required_amenities": wanted,
        "max_price_per_night": rng.choice([None, 100, 150, 250])}}
    ids = [i["property_id"] for i in items]
    winner, runner_up = ids[0], ids[1]
    messages = []
    for agent in ("matcher", "value", "risk"):
        order = ids[:]
        rng.shuffle(order)
        order = order[: rng.randint(1, min(10, count))]
        scores = sorted((round(rng.uniform(0.05, 1), 2) for _ in order), reverse=True)
        ranking = [{"property_id": pid, "score": score, "factors": {"a": score}}
                   for pid, score in zip(order, scores, strict=True)]
        if agent == "risk":
            for row in ranking:
                row["signals"] = [
                    {"name": rng.choice(["unresponsive_host", "unusual_nightly_price", "cleanliness_complaints"]),
                     "status": rng.choice(["CLEAR", "FLAGGED", "INSUFFICIENT_DATA"]),
                     "evidence": (f"Complaint rate is {rng.randint(0, 40)}.{rng.randint(0, 9)}% "
                                  f"across {rng.randint(1, 90)} reviews.")}
                    for _ in range(rng.randint(1, 3))]
        if rng.random() < 0.15:
            continue  # this agent never reported
        messages.append({"event_type": "debate.round.0.opinion", "idempotency_key": f"opinion-{agent}-{seed}",
                         "payload": {"agent": agent, "ranking": ranking}})
    keep, switch, abstain = rng.randint(0, 4), rng.randint(0, 2), rng.randint(0, 3)
    final = {
        "task_id": TASK_ID, "plan_id": "plan-1", "status": "AWAITING_APPROVAL", "outcome": "CONSENSUS",
        "recommended_property_id": winner, "runner_up_property_id": runner_up if rng.random() < 0.8 else None,
        "confidence": rng.choice([0.55, 0.8, 1.0, 0.35]),
        "decision_rule_applied": f"A strict majority ({keep} of {keep + switch} non-abstaining votes) selected {winner}.",
        "rationale": ["x"], "risks": [], "limitations": rng.choice([[], ["The risk assessment used synthetic data."]]),
        "missing_agents": rng.choice([[], ["risk"]]), "availability_verified_at": "2026-11-29T20:45:45.608Z",
        "vote_tally": {"KEEP": keep, "SWITCH": switch, "ABSTAIN": abstain, "by_property": {winner: keep}},
        "dissent": [{"agent": "matcher", "vote": "SWITCH", "chosen_property_id": runner_up,
                     "reason": f"Switched to {runner_up} because it is cheaper."}] if switch else [],
    }
    return pool, messages, final


def run_agent(pool, messages, final, writer=None, state="AWAITING_APPROVAL"):
    agent = ExplainerAgent(FakePools(pool), FakeHistory(messages), writer)
    ids = {p["property_id"] for p in pool["properties"]}
    ctx = Context({"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID, "state": state}, ids,
                  ActionGuard("explainer"))
    envelope = make_envelope("ai.results.final", "ai_task", TASK_ID, final, actor_id="agent-chair",
                             idempotency_key=f"final-{TASK_ID}", trace_id=TRACE_ID)
    return agent, agent.handle(envelope, ctx), ids


def explained_envelope(output, **overrides):
    payload = {**output.payload, **overrides}
    return make_envelope(output.event_type, "ai_task", TASK_ID, payload, actor_id="agent-explainer",
                         idempotency_key=f"explained-{TASK_ID}", trace_id=TRACE_ID)


def test_fifty_explanations_contain_no_invented_property_id_number_or_name():
    invented = 0
    for seed in range(50):
        pool, messages, final = scenario(seed)
        _, [output], ids = run_agent(pool, messages, final)
        payload = output.payload
        text, facts = payload["explanation_text"], payload["evidence_facts"]
        fact_text = " ".join(f["fact"] for f in facts)
        assert check_grounded(text, facts) == [], (seed, text)
        assert {normal_number(n) for n in NUMBER.findall(text)} <= {normal_number(n) for n in NUMBER.findall(fact_text)}
        assert set(PROPERTY_ID.findall(text)) <= set(PROPERTY_ID.findall(fact_text))
        assert set(QUOTED.findall(text)) <= set(QUOTED.findall(fact_text))
        assert not set(PROPERTY_ID.findall(text)), f"seed {seed}: ids should be shown as names"
        assert all(f["source_ref"].split(":", 1)[0] in {"pool", "message", "final"} for f in facts)
        check_output(explained_envelope(output), task={"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID},
                     pool_ids=ids, agent="explainer")
        invented += len(check_grounded(text, facts))
    assert invented == 0


def test_the_explanation_names_the_winner_the_price_the_votes_and_the_remaining_risks():
    pool, messages, final = scenario(3)
    pool["properties"][0].update(title="Garden loft", nightly_price=120)
    [signal_row] = [m for m in messages if m["payload"]["agent"] == "risk"][:1] or [None]
    _, [output], _ = run_agent(pool, messages, final)
    text = output.payload["explanation_text"]
    assert "“Garden loft”" in text and "$120 per night" in text
    assert "Remaining risks:" in text and "The debate:" in text
    assert output.event_type == "ai.results.explained"
    assert output.payload["generated_by"] == {"method": "template"}
    assert signal_row is None or isinstance(signal_row, dict)


def test_risk_signals_are_quoted_from_the_stored_evidence_and_clear_ones_are_left_out():
    pool, messages, final = scenario(1)
    winner = final["recommended_property_id"]
    messages = [m for m in messages if m["payload"]["agent"] != "risk"] + [{
        "event_type": "debate.round.0.opinion", "idempotency_key": "risk-op",
        "payload": {"agent": "risk", "ranking": [{"property_id": winner, "score": 0.8, "signals": [
            {"name": "unresponsive_host", "status": "FLAGGED",
             "evidence": "Host response rate is 61% and median reply time is 190 minutes."},
            {"name": "cleanliness_complaints", "status": "CLEAR",
             "evidence": "Complaint rate is 3.9% across 27 cleanliness reviews."},
            {"name": "unusual_nightly_price", "status": "INSUFFICIENT_DATA", "evidence": "Only 2 comparable listings."},
        ]}]}}]
    final["missing_agents"], final["limitations"] = [], []
    _, [output], _ = run_agent(pool, messages, final)
    text = output.payload["explanation_text"]
    assert "Flagged on unresponsive host: Host response rate is 61% and median reply time is 190 minutes." in text
    assert "Not enough data on unusual nightly price: Only 2 comparable listings." in text
    assert "Flagged: Missing requested amenities: kitchen, wifi." in explain_with_signal(
        "missing_requested_amenities", "Missing requested amenities: kitchen, wifi.")
    assert "3.9%" not in text
    refs = {f["source_ref"] for f in output.payload["evidence_facts"]}
    assert "message:risk-op" in refs


def test_a_missing_agent_is_a_stated_limitation_and_no_risk_signals_is_stated_too():
    pool, messages, final = scenario(2)
    messages = [m for m in messages if m["payload"]["agent"] != "risk"]
    final["missing_agents"], final["limitations"] = ["risk"], []
    _, [output], _ = run_agent(pool, messages, final)
    assert "The risk agent did not report in time, so its view is missing." in output.payload["explanation_text"]
    final["missing_agents"] = []
    _, [output], _ = run_agent(pool, messages, final)
    assert "The risk check flagged no remaining concerns for this stay." in output.payload["explanation_text"]


def test_a_no_match_result_is_explained_without_a_property():
    pool, messages, final = scenario(4)
    final.update(outcome="NO_MATCH", recommended_property_id=None, runner_up_property_id=None,
                 limitations=["No property met the minimum rating."], dissent=[],
                 vote_tally={"KEEP": 0, "SWITCH": 0, "ABSTAIN": 0})
    final["decision_rule_applied"] = "No property qualified."
    _, [output], _ = run_agent(pool, messages, final)
    assert output.payload["explanation_text"].startswith("No stay in the candidate pool matched your request.")
    assert check_grounded(output.payload["explanation_text"], output.payload["evidence_facts"]) == []


def test_a_grounded_model_text_is_used_and_labelled_with_its_model():
    pool, messages, final = scenario(5)
    reply = lambda facts: " ".join(f["fact"] for f in facts if f["section"] == "why")  # noqa: E731
    writer = FakeWriter(reply=reply)
    _, [output], _ = run_agent(pool, messages, final, writer)
    assert output.payload["generated_by"] == {"method": "llm", "model": "fake-model"}
    assert writer.seen and all({"fact", "source_ref", "section"} <= set(f) for f in writer.seen)


@pytest.mark.parametrize("bad_text", [
    "We recommend “Garden loft” because it costs only $1 per night.",      # invented number
    "Also consider “Moonlight villa” which has a pool.",                     # invented property name
    "Take a look at property-424242 as well.",                               # invented property id
    "The area is famous for its lively nightlife, museums and sandy beaches.",  # claims with nothing behind them
    "",                                                                      # nothing
])
def test_a_model_text_that_invents_something_is_replaced_by_the_template(bad_text):
    pool, messages, final = scenario(6)
    _, [output], _ = run_agent(pool, messages, final, FakeWriter(reply=bad_text))
    assert output.payload["generated_by"] == {"method": "template"}
    assert bad_text not in output.payload["explanation_text"] or bad_text == ""
    assert check_grounded(output.payload["explanation_text"], output.payload["evidence_facts"]) == []


def test_an_unavailable_model_falls_back_to_the_template():
    pool, messages, final = scenario(7)
    _, [output], _ = run_agent(pool, messages, final, FakeWriter(error=ExplanationWriterUnavailable("down")))
    assert output.payload["generated_by"] == {"method": "template"}


def test_the_ollama_writer_strips_thinking_and_reports_failures():
    import httpx

    def handler(request):
        if request.url.path != "/api/generate":
            return httpx.Response(404)
        return httpx.Response(200, json={"response": "<think>reasoning</think>\nIt costs $120 per night."})

    client = httpx.Client(base_url="http://ollama", transport=httpx.MockTransport(handler))
    writer = OllamaExplanationWriter("http://ollama", "m", client=client)
    facts = [{"fact": "It costs $120 per night.", "source_ref": "x", "section": "why"}]
    assert writer.write(facts) == "It costs $120 per night."
    down = OllamaExplanationWriter("http://ollama", "m", client=httpx.Client(
        base_url="http://ollama", transport=httpx.MockTransport(lambda request: httpx.Response(500))))
    with pytest.raises(ExplanationWriterUnavailable):
        down.write([])


def test_the_harness_rejects_an_ungrounded_or_malformed_explanation_from_any_agent():
    pool, messages, final = scenario(8)
    _, [output], ids = run_agent(pool, messages, final)
    task = {"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": POOL_ID}

    def codes(**overrides):
        with pytest.raises(InvalidOutput) as caught:
            check_output(explained_envelope(output, **overrides), task=task, pool_ids=ids, agent="explainer")
        return set(caught.value.codes)

    text = output.payload["explanation_text"]
    assert "UNGROUNDED" in codes(explanation_text=text + " It also costs $7 per night.")
    assert "UNGROUNDED" in codes(explanation_text=text + " Try property-999999 too.")
    assert "EVIDENCE_FACTS" in codes(evidence_facts=[{"fact": "x"}])
    assert "EVIDENCE_FACTS" in codes(evidence_facts=[])
    assert "GENERATED_BY" in codes(generated_by={"method": "guess"})
    assert "GENERATED_BY" in codes(generated_by={"method": "llm"})


def test_the_runner_publishes_a_valid_explanation_and_the_guard_allows_what_the_explainer_does():
    pool, messages, final = scenario(9)
    agent = ExplainerAgent(FakePools(pool), FakeHistory(messages))
    ids = {p["property_id"] for p in pool["properties"]}
    publisher = FakePublisher()
    runner = AgentRunner(agent, FakeLookup(ids), publisher, StepLogger("agent-explainer", lambda entry: None), deadline_s=15)
    runner.handle(make_envelope("ai.results.final", "ai_task", TASK_ID, final, actor_id="agent-chair",
                                idempotency_key=f"final-{TASK_ID}", trace_id=TRACE_ID))
    [(topic, envelope)] = publisher.sent
    assert topic == "ai.results" and envelope["event_type"] == "ai.results.explained"
    assert envelope["idempotency_key"] == f"ai.results.explained-{TASK_ID}"
    # approvals and explanations share the topic: the explainer ignores everything but the final
    publisher.sent.clear()
    runner.handle(make_envelope("ai.results.explained", "ai_task", TASK_ID, envelope["payload"], actor_id="x",
                                idempotency_key="other", trace_id=TRACE_ID))
    assert publisher.sent == []
    with pytest.raises(ActionNotPermitted):
        ActionGuard("explainer").check("read_availability")


def test_without_a_pool_the_explainer_fails_permanently_and_with_an_unreadable_pool_it_retries():
    pool, messages, final = scenario(10)
    agent = ExplainerAgent(FakePools(pool), FakeHistory(messages))
    envelope = make_envelope("ai.results.final", "ai_task", TASK_ID, final, actor_id="agent-chair",
                             idempotency_key=f"final-{TASK_ID}", trace_id=TRACE_ID)
    no_pool = Context({"task_id": TASK_ID, "trace_id": TRACE_ID, "state": "AWAITING_APPROVAL"}, set(),
                      ActionGuard("explainer"))
    with pytest.raises(PermanentError, match="no candidate pool"):
        agent.handle(envelope, no_pool)
    gone = Context({"task_id": TASK_ID, "trace_id": TRACE_ID, "pool_id": "pool-gone", "state": "AWAITING_APPROVAL"}, set(),
                   ActionGuard("explainer"))
    with pytest.raises(TransientError):
        agent.handle(envelope, gone)


def test_a_recommended_property_that_is_not_in_the_stored_pool_is_refused():
    pool, messages, final = scenario(11)
    final["recommended_property_id"] = "property-not-in-the-pool"
    with pytest.raises(PermanentError, match="not in the stored pool"):
        build_facts(final, pool, messages)


def test_template_text_keeps_facts_in_sections_and_ends_every_sentence():
    pool, messages, final = scenario(12)
    facts = build_facts(final, pool, messages)
    text = template_text(facts)
    assert all(paragraph.strip().endswith(".") for paragraph in text.split("\n\n"))
    assert text.index("The debate:") < text.index("Remaining risks:")


def test_the_facts_quote_the_stored_values_not_just_something_self_consistent():
    """check_grounded only proves the text matches the facts. This proves the facts match the stored pool and result."""
    for seed in range(50):
        pool, messages, final = scenario(seed)
        winner = next(p for p in pool["properties"] if p["property_id"] == final["recommended_property_id"])
        by_ref: dict[str, list[str]] = {}
        for item in build_facts(final, pool, messages):
            by_ref.setdefault(item["source_ref"], []).append(item["fact"])
        ref = f"pool:{POOL_ID}/{winner['property_id']}"
        price = winner["nightly_price"]
        shown = f"${price:,.0f}" if price == int(price) else f"${price:,.2f}"
        assert by_ref[f"{ref}/nightly_price"] == [f"It costs {shown} per night."]
        assert f"{winner['rating']} out of 5 from {winner['review_count']} reviews" in by_ref[f"{ref}/rating"][0]
        assert by_ref[f"{ref}/capacity"] == [f"It sleeps up to {winner['capacity']} guests."]
        assert str(final["confidence"]) in by_ref[f"final:{TASK_ID}/confidence"][0]
        tally = final["vote_tally"]
        assert (f"keep {tally['KEEP']}, switch {tally['SWITCH']} and abstain {tally['ABSTAIN']}"
                in by_ref[f"final:{TASK_ID}/vote_tally"][0])
        for agent in ("matcher", "value", "risk"):
            message = next((m for m in messages if m["payload"]["agent"] == agent), None)
            if message is None:
                assert not any(f"The {agent} agent" in f for facts in by_ref.values() for f in facts if "placed it" in f)
                continue
            order = [r["property_id"] for r in message["payload"]["ranking"]]
            mine = by_ref[f"message:{message['idempotency_key']}"]
            if winner["property_id"] in order:
                row = message["payload"]["ranking"][order.index(winner["property_id"])]
                expected = (f"The {agent} agent placed it number {order.index(winner['property_id']) + 1} of {len(order)} "
                            f"with a score of {row['score']}.")
                assert expected in mine
            else:
                assert f"The {agent} agent did not rank it in its top {len(order)}." in mine


def explain_with_signal(name, evidence):
    pool, messages, final = scenario(1)
    winner = final["recommended_property_id"]
    messages = [m for m in messages if m["payload"]["agent"] != "risk"] + [{
        "event_type": "debate.round.0.opinion", "idempotency_key": "risk-op",
        "payload": {"agent": "risk", "ranking": [{"property_id": winner, "score": 0.8, "signals": [
            {"name": name, "status": "FLAGGED", "evidence": evidence}]}]}}]
    final["missing_agents"], final["limitations"] = [], []
    _, [output], _ = run_agent(pool, messages, final)
    return output.payload["explanation_text"]
