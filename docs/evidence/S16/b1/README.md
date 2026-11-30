# B1: agents read the active version

Run on 2026-11-30 (UTC) on one laptop with the full local stack (Kafka, MongoDB, MySQL, all services and the seven AI agents) started with `scripts/run_services.sh up` from this branch.

## What changed

- The matcher and value agents read their ACTIVE record in `agent_versions` for every new request and score with its `weights`. Reading the registry is the `read_versions` action, allowed for these two agents only.
- With no registry, no ACTIVE record, or a record whose weights are not usable, the agent uses its fixed weights and records `matcher-v1` or `value-v1`.
- Every round 0 opinion records the version it used in `agent_version`.
- On startup each agent creates the registry indexes, then seeds its fixed weights as `matcher-v1` or `value-v1` (ACTIVE) when it has no ACTIVE version, so the first promote has something to roll back to.

## Live check

Command, from `services/ai-service` with `AI_REVIEWER_TOKEN` set to the token the AI service was started with:

```
python -m app.harness.version_check --agent matcher --output ../../docs/evidence/S16/b1/version-check-matcher.json
python -m app.harness.version_check --agent value --output ../../docs/evidence/S16/b1/version-check-value.json
```

Each run creates two listings in a new city, `cheap` (80 per night, no amenities) and `roomy` (160 per night, wifi, kitchen, pool, gym), and sends the same request three times: before a promote, after it, and after the rollback. The candidate changes only the weights. It is promoted and rolled back through `POST /ai/versions/{id}/promote` and `/rollback`.

### Matcher

Candidate `matcher-v2-check-20261130t032304z`: price_fit 0.8, amenity_fit 0.1, rating_fit 0.1. Both listings are new, with rating 0 and no reviews.

| Run | Recorded agent_version | Matcher ranking (score) | Final recommendation |
|---|---|---|---|
| Before promote | matcher-v1 | roomy 0.575, cheap 0.35 | roomy |
| After promote | matcher-v2-check-20261130t032304z | cheap 0.8, roomy 0.5 | roomy |
| After rollback | matcher-v1 | roomy 0.575, cheap 0.35 | roomy |

### Value

Candidate `value-v2-check-20261130t032302z`: rating_price_ratio 0.1, amenity_extras 0.8, review_confidence 0.1.

New listings have rating 0 and no reviews, and with those values only the extra amenities factor counts, so no weight change can reorder them. For this run the check set the rating and review count of its own two listings directly in MySQL: `cheap` 4.8 with 40 reviews, `roomy` 4.2 with 3 reviews. These are test values set by the check, not ratings from real reviews. Only the two listings created by the check were changed. The JSON file records this as `rating_source` for each listing.

| Run | Recorded agent_version | Value ranking (score) | Final recommendation |
|---|---|---|---|
| Before promote | value-v1 | cheap 0.657778, roomy 0.585 | roomy |
| After promote | value-v2-check-20261130t032302z | roomy 0.8795, cheap 0.184889 | roomy |
| After rollback | value-v1 | cheap 0.657778, roomy 0.585 | roomy |

### Result

All six checks passed for both agents: the version recorded in the stored debate message followed the registry, the promote changed the agent's top choice, and the rollback restored the same version and the same ranking. Every debate reached AWAITING_APPROVAL with 19 stored messages. The task and trace ids for each run are in the JSON files.

The final recommendation stayed `roomy` in every run, because the chair decides from all the opinions and the other agents did not change. One agent's version changes that agent's opinion, not the outcome of the debate by itself.

The candidate's `evaluation` entries say `NOT_MEASURED`. The registry requires an evaluation before a promote, and no benchmark labels exist yet. These runs check that the version switch works. They do not measure whether a candidate is better: that is task B4, after the labels.

## Tests

- `b1-tests.txt`: 134 tests passed, including the new `test_versions.py` and `test_version_check.py`. The tests on a real MongoDB ran against the local MongoDB and were not skipped.
- `b1-ruff.txt`: `ruff check .` over the whole repo.
- The full ai-service suite: 542 passed and 1 failed. The failure, `test_requests_real.py::test_ten_parallel_requests_with_one_key_make_exactly_one_task_and_the_event_lands_on_the_broker`, also fails on main when the live stack is running. The test reads every message on the live `ai.requests` topic and expects a `guest_id` that the stack's parsed events do not carry.
