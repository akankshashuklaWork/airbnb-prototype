"""Stand-in explainer for the US-30 browser run: publishes one hand-made ai.results.explained for a task.

Usage (repo root): PYTHONPATH=shared/event-contracts/src:shared/platform/src .venv/bin/python <this file> TASK_ID TRACE_ID
"""

import sys

from event_contracts import get_registry, sample_envelope
from platform_kit import ValidatingProducer

TEXT = (
    "We recommend property-0002. Two of three agents first preferred property-0001, but the risk checker showed its "
    "host cancels far more often, and the matcher switched its vote. The cheaper place stays the runner-up."
)
FACTS = [
    {"fact": "Host of property-0001 cancelled 12% of stays", "source_ref": "property_features"},
    {"fact": "Host of property-0002 cancelled 1% of stays", "source_ref": "property_features"},
]

task_id, trace_id = sys.argv[1:3]
envelope = sample_envelope("ai.results.explained", trace_id=trace_id, idempotency_key=f"explained-{task_id}")
envelope["payload"] = {**envelope["payload"], "task_id": task_id, "explanation_text": TEXT, "evidence_facts": FACTS}
producer = ValidatingProducer("127.0.0.1:9092", "evidence-agents")
producer.publish(get_registry().topic_for_event_type("ai.results.explained"), envelope)
producer.flush()
