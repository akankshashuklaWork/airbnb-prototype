"""Stand-in agents for the US-30 browser run: publishes one hand-made debate for a task, one message every 1.2 s.

Usage (repo root): PYTHONPATH=shared/event-contracts/src:shared/platform/src .venv/bin/python <this file> TASK_ID TRACE_ID
There are no real agents yet (US-25 to 28); every payload here is invented.
"""

import sys
import time

sys.path[:0] = ["shared/event-contracts/src", "shared/platform/src"]
from event_contracts import get_registry, sample_envelope  # noqa: E402
from platform_kit import ValidatingProducer  # noqa: E402

tid, trace = sys.argv[1:3]
reg = get_registry()
p = ValidatingProducer("127.0.0.1:9092", "evidence-agents")


def send(et, key, **pl):
    e = sample_envelope(et, trace_id=trace, idempotency_key=f"d4-{tid}-{key}")
    e["payload"] = {**e["payload"], "task_id": tid, **pl}
    p.publish(reg.topic_for_event_type(et), e)
    p.flush()
    time.sleep(1.2)


send(
    "ai.requests.parsed",
    "parsed",
    requirements={"city": "San Jose", "guests": 2, "max_price": 250, "amenities": ["parking", "kitchen"], "min_rating": 4.5},
)
send(
    "debate.round.0.opinion",
    "m",
    agent="matcher",
    top1="property-0001",
    confidence=0.82,
    reasons=["Price is under the budget", "Has parking and a kitchen"],
)
send(
    "debate.round.0.opinion",
    "r",
    agent="risk",
    top1="property-0002",
    confidence=0.64,
    reasons=["Host cancels rarely", "Fewer cleanliness complaints"],
)
send(
    "debate.round.0.opinion",
    "v",
    agent="value",
    top1="property-0001",
    confidence=0.71,
    reasons=["Best rating for the price"],
)
send(
    "debate.round.1.challenge",
    "c1",
    challenge_id="c1",
    to_agent="risk",
    kind="DISAGREEMENT",
    question="You rank property-0002 first. Why is it better than property-0001?",
    subject_property_id="property-0002",
    rival_property_id="property-0001",
    disagreement={
        "score": 0.5,
        "top1_by_agent": {"matcher": "property-0001", "risk": "property-0002", "value": "property-0001"},
    },
)
send(
    "debate.round.1.challenge",
    "c2",
    challenge_id="c2",
    to_agent="auditor",
    kind="AUDIT",
    question="Does the ranking treat all hosts the same way?",
    subject_property_id="property-0001",
    disagreement={},
)
send(
    "debate.round.2.response",
    "r1",
    challenge_id="c1",
    agent="risk",
    answer="Its host has cancelled 1% of stays; the other 12%.",
)
send(
    "debate.round.2.vote",
    "vm",
    agent="matcher",
    vote="SWITCH",
    chosen_property_id="property-0002",
    reason="Safety outweighs a small price gap",
)
send("debate.round.2.vote", "vv", agent="value", vote="KEEP", reason="Still the better value")
send("debate.round.2.vote", "va", agent="auditor", vote="ABSTAIN", reason="Not enough evidence either way")
send(
    "ai.results.final",
    "final",
    recommended_property_id="property-0002",
    confidence=0.7,
    outcome="RESOLVED_BY_RULE",
    missing_agents=[],
    dissent=[{"agent": "value", "reason": "preferred the cheaper place"}],
)
