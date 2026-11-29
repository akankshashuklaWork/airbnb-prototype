# US-27 Risk Analysis

The risk agent independently evaluates each property in the parsed request pool. It reads the frozen pool from MongoDB `property_pools` and host and review signals from `property_features`. It publishes one `debate.round.0.opinion` event and does not subscribe to peer opinions.

## Feature document

Each property requires a document with this shape:

```json
{
  "property_id": "property-0001",
  "host_id": "host-0001",
  "host_cancel_rate": 0.02,
  "host_stay_count": 20,
  "cleanliness_complaint_rate": 0.02,
  "cleanliness_review_count": 20,
  "response_rate": 95.0,
  "response_time": 60
}
```

Rates for cancellations and cleanliness complaints are fractions from 0 to 1. `response_rate` is a percentage from 0 to 100. `response_time` is the median number of minutes to a host's first reply or decision. Counts are non-negative integers.

Missing feature documents, invalid values, and mismatched host IDs fail explicitly. Cancellation history with fewer than five stays and cleanliness history with fewer than five reviews are marked `INSUFFICIENT_DATA`, not treated as clear. Confidence is the fraction of the five signals with enough data to assess.

## Deterministic rules

| Signal | Trigger |
|---|---|
| Repeated host cancellations | Cancellation rate is at least 10 percent and there are at least five stays |
| Cleanliness complaints | Complaint rate is at least 10 percent and there are at least five reviews |
| Missing requested amenities | At least one requested amenity is absent from the property |
| Unusual nightly price | Price is below half or above twice the median price in the candidate pool |
| Unresponsive host | Response rate is below 80 percent or median response time exceeds 1440 minutes |

Each assessed signal has equal weight. The ranking score is one minus the share of assessed signals that are flagged. Higher scores rank first. Ties are ordered by property ID. The ranking includes each signal status, evidence, and triggered flag. At most ten properties are returned.

## Run and test

From the repository root, run the focused tests with:

```sh
.venv/bin/python -m pytest services/ai-service/tests/test_risk_agent.py -q
```

Run the agent with the same environment variables used by the parser:

```sh
PYTHONPATH=services/ai-service:shared/event-contracts/src:shared/platform/src .venv/bin/python -m app.agents.run_risk
```

The worker consumes `ai.requests` and `debate.round.1` with its own `agent-risk` consumer group. It handles parsed request events and ignores other event types. Before running it against a real task, populate `property_features` for every property in the task pool.
