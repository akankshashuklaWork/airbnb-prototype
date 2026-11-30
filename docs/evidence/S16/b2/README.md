# B2: live reflection in the matcher and risk agents

Run on 2026-11-30 (UTC) on one laptop with the full local stack (Kafka, MongoDB, MySQL, all services and the seven AI agents) started with `scripts/run_services.sh up` from this branch.

## What changed

- The matcher and risk agents run the five checks (constraint, evidence, risk, conflict, action) on their own round 0 ranking before they publish it: one initial pass and at most one revision. The rules for each check are in `evaluation/README.md` under Live reflection.
- The result is stored in the opinion as `reflection`: `cycles` 1, the five first pass `checks`, `action` (KEEP, REVISE or REJECT), `reason`, and `revision` (dropped properties and the five checks after the revision) when one ran.
- `AI_REFLECTION=off` gives the old output (one check, `cycles` 0), so the same agents can be compared with reflection on and off. The default is on.

## Live run, reflection off and on

Command, from `services/ai-service`, once with the agents started with `AI_REFLECTION=off` and once with `AI_REFLECTION=on`:

```
python -m app.harness.reflection_check --label reflection-off --output ../../docs/evidence/S16/b2/reflection-off.json
python -m app.harness.reflection_check --label reflection-on --output ../../docs/evidence/S16/b2/reflection-on.json
```

Each run creates three new listings in a new city and sends "... under $100 per night with wifi and kitchen". The parser read the budget as 100 in both runs. The listings: `over-budget` (120 per night, wifi and kitchen), `mid` (95, wifi), `within-budget` (90, no amenities).

| | Reflection off | Reflection on |
|---|---|---|
| Matcher ranking | over-budget 0.691667, mid 0.55, within-budget 0.35 | mid 0.55, within-budget 0.35 |
| Matcher reflection | cycles 0, one check, KEEP | cycles 1, five checks, risk failed, REVISE: dropped over-budget, all five passed after the revision |
| Risk ranking | over-budget 0.75, within-budget 0.6, mid 0.6 | over-budget 1.0, within-budget 0.4, mid 0.25 |
| Risk reflection | cycles 0, one check, KEEP | cycles 1, five checks, KEEP |
| Final recommendation | over-budget | over-budget |
| Task state | AWAITING_APPROVAL | AWAITING_APPROVAL |

Task and trace ids: off `task-08dd9acc-c59c-404a-aa9b-e3ff08076702` / `trace-c5c63d33-f7d6-4a31-bf3d-1e2739bd1c97`, on `task-d40c4c22-92ca-4f29-815a-a6f8c9087efb` / `trace-62b3cae8-2ba5-4169-b75e-c4a3ae555b3d`. The full opinions, including every check note, are in the JSON files.

With reflection on, the matcher's risk check caught that its top choice was over the guest's budget, and the matcher dropped it in its one revision. The final recommendation was still `over-budget` in this run: the chair decides from all three opinions, and the risk agent scored `over-budget` highest (1.0). Reflection changes the opinion of the agent that runs it; whether that changes the final result depends on the other agents.

The risk scores differ between the two runs because each run creates new listings, and their host and review features are the synthetic seed values from `seed_features`, which depend on the property id. They are not real host data. In an earlier run of the same check during development, the risk agent scored the listings differently and the final recommendation moved from `over-budget` to `mid` with reflection on; that run is not saved here, so it is not evidence.

## Not measured yet

This is one constructed case, chosen to show a revision. It does not show how often reflection helps. The brief asks for precision, latency and approval with reflection on and off on the 50 benchmark requests, which needs the two human label files and the adjudication (tasks C1 and D1). That comparison is still to do.

## Tests

- `b2-tests.txt`: 190 tests passed: the new `test_reflection.py` (24), and the agent, risk, harness, version, chair, concurrent debate and fault injection tests.
- `b2-ruff.txt`: `ruff check .` over the whole repo.
- The full ai-service suite: 566 passed and 1 failed. The failure, `test_requests_real.py::test_ten_parallel_requests_with_one_key_make_exactly_one_task_and_the_event_lands_on_the_broker`, also fails on main when the live stack is running. The test reads every message on the live `ai.requests` topic and expects a `guest_id` that the stack's parsed events do not carry.

## On and off over the 50 benchmark requests

Run on 2026-11-30 (UTC) on one laptop, full local stack on main including #165, benchmark MySQL from B3 (`evaluation/README.md`), Ollama not running so the parser used its rules. `benchmark_run` was run once with every agent started with `AI_REFLECTION=on` and once with `AI_REFLECTION=off`, and `reflection_compare` compared the two (`comparison-50.json`; the rankings themselves are not kept, because they were made before the labels).

| | Reflection on | Reflection off |
|---|---|---|
| Debates finished, errors | 50 of 50, 0 | 50 of 50, 0 |
| Matcher and risk reflection | KEEP in 50 of 50 each | not run (cycles 0) |
| Outcomes | CONSENSUS 50 | CONSENSUS 50 |
| Approval check (city, guests, budget, every required amenity) | 50 of 50 | 50 of 50 |
| Latency median, 95th percentile, mean (ms) | 184, 322, 197.8 | 179.5, 343, 202.2 |
| Requests whose recommendation changed | none | |
| Requests whose ranking changed, in any of the four configurations | none | |

Reflection did not change any result on this benchmark. Since #165 the parser asks property search only for properties within the guest's budget and with every required amenity, so the pool has nothing the checks would remove: the matcher's risk check looks for an over-budget property ranked above one within budget, and the constraint check for a property outside the city, guest count, type or minimum rating, which search already filters. The latency differences are a few milliseconds in one run of each and are not claimed as an effect. The case where reflection does act, an over-budget listing in the pool, is the constructed run above.

Precision, recall and rank with reflection on and off need the adjudicated labels, which do not exist yet: once they are committed, both runs are made again (a run has to start after the adjudication) and scored with `python -m evaluation.runner --runs-dir FOLDER --output-dir RESULTS`.

Tests: `tests/test_reflection_compare.py`, 5 tests. Each of these deliberate breaks made one fail: budget checked with `<`, a changed recommendation not reported, a run with mixed cycles accepted as on.

## Precision with reflection on and off

Re-run after D1's adjudication (the first run, against a rule-based provisional one, is in `docs/evidence/S16/benchmark-provisional/`, superseded): `docs/evidence/S16/benchmark-final/` (`reflection-comparison-50.json`). Precision, recall and the rank of the top choice are identical with reflection on and off for every configuration, no recommendation or ranking changed, and the matcher and the risk agent answered KEEP in all 50 debates in both runs. Median latency 189.5 ms with reflection on, 196 ms off.
