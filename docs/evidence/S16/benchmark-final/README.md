# The 50-request benchmark, run after the adjudication (B3, with B2 and B4)

These runs replace `docs/evidence/S16/benchmark-provisional/`, whose numbers were scored against a rule-made adjudication. These are scored against the committed `evaluation/labels/adjudication.json` (#187, adjudicated 2026-11-30T16:52:21Z), and every run started after it.

**What is still not final.** The labels behind the adjudication are not two independent human passes: `reviewer_a.json` says it started from an AI-generated draft that a team member reviewed and edited, and the adjudicator (`shrusti`) is also reviewer B. If an independent second human labeling replaces reviewer A, the adjudication has to be redone and these runs repeated. Read every number below with that limit.

## What was run

On 2026-11-30 (UTC), one laptop, the full local stack started from main (`dc89b58`, which includes #165, #184 and #187; every agent its own process), the benchmark MySQL from B3 part 1 on port 3317, a MongoDB database of its own (`MONGO_DB=rental_benchmark`) and Redis database 5, so the dev data was not touched. Ollama was not running, so the parser used its rules (they read all 50 prompts exactly as the dataset's constraints, see B3). Each prompt was sent with the same stay appended ("The stay is from 2027-03-10 to 2027-03-13."). `python -m app.harness.benchmark_run`, three times, the stack restarted between runs:

| Run | Setting | Started (UTC) | Debates finished, errors | Missing agents | Replays matching the stored decision | Auditor changed the recommendation |
|---|---|---|---|---|---|---|
| `runs/main` | reflection on, value-v1 | 17:21:50 | 50, 0 | none | 50 of 50 | 0 of 50 |
| `runs/reflection-off` | `AI_REFLECTION=off`, value-v1 | 17:23:42 | 50, 0 | none | 50 of 50 | 0 of 50 |
| `runs/value-v2` | reflection on, `AI_EVALUATE_VERSION=evaluation/versions/value-v2.json` | 17:25:33 | 50, 0 | none | 50 of 50 | 0 of 50 |

Each run's `run-log.json` records, per request, the text sent, `task_id`, `trace_id`, latency, outcome, each agent's version and reflection result. The run's agent versions and reflection cycles in the log match its setting (value-v1 or value-v2; cycles 1 or 0). The `main` run's four configuration files are also copied to `evaluation/raw-runs/` and scored by `python -m evaluation.runner` into `evaluation/results/` (identical summary to `metrics/main`). Scoring: `python -m evaluation.runner --labels-dir evaluation/labels --runs-dir runs/RUN --output-dir metrics/RUN`.

The `main` run's metrics were also written to the dev MongoDB (`rental_mongo.eval_runs`, `--persist-mongo`), so the AI dashboard shows precision@10 and recall@10.

## B3: results (`metrics/main`)

| Configuration | Precision@10 | Recall@10 | Mean rank of the top choice | Top choice missed |
|---|---|---|---|---|
| Human "ceiling" (each reviewer against the adjudication) | 0.449 | 0.779 | 12.15 | 4% |
| Filter-count baseline | 0.492 | 0.815 | 31.32 | 14% |
| Single-agent matching | 0.494 | 0.817 | 38.68 | 18% |
| Full debate without the auditor | 0.476 | 0.797 | 31.74 | 14% |
| Full debate with the auditor | 0.476 | 0.797 | 31.74 | 14% |

Per category (precision, mean rank), baseline against the debate with the auditor: budget 0.73, 3.6 against 0.62, 3.1; city visit 0.47, 25.9 against 0.53, 25.6; family 0.61, 22.1 against 0.59, 23.6; outdoors 0.17, 82.5 against 0.16, 83.6; work trip 0.48, 22.5 against 0.48, 22.8. `metrics/main/metrics.csv` has every row.

How to read the "ceiling": it is below the systems here, so it is not an upper bound. The adjudicated relevant sets are drawn from the two reviewers' lists and keep the closest options where few places meet the request, so a reviewer's own top-10 contains places the adjudicator did not keep, while the systems' short lists (the AI pool holds only places that meet the guest's limits) are mostly inside it. 35 of the 50 pools hold ten places or fewer, so the systems list the same places in a different order.

**The debate does not beat the baseline.** Precision is lower in 8 requests, higher in 4 (R-006, R-016, R-021, R-046) and equal in 38. The rank of the top choice is worse in 21, better in 12 and equal in 17. The single-agent matcher has the worst rank because it lists only its top 10, so a top choice below tenth place counts as missed.

## B3: every case where the debate does not beat the baseline

Lower precision in 8 (R-005, R-007, R-015, R-022, R-029, R-030, R-040, R-045), one cause in all of them, checked against the stored round 0 opinions: each agent publishes only its top 10, and the chair's consolidated ranking averages the three agents' scores counting a property an agent did not list as 0. In these pools (13 to 21 properties) the relevant properties pushed out of the debate's top ten, such as P-0008, P-0123 and P-0163 (R-005), P-0100 (R-007, R-015, R-029), P-0078 (R-022), P-0040, P-0185 and P-0135 (R-040) and P-0106 and P-0151 (R-045), were each listed by the matcher only. **Tried, and not a fix:** counting an unlisted property at an agent's last listed score (when that agent's list was cut at ten) instead of 0 brought those properties back into the consolidated ranking but did not raise precision (0.476 to 0.468, mean rank 31.74 to 31.96; worse in 6 requests, better in 2), see `docs/evidence/S16/consolidation-experiment-20261206/`. So the zero is where those properties dropped out, but it is not the whole reason the debate trails the baseline: the baseline is the search order (rating, highest first), the adjudicated labels favour well-rated places, and the agents also weigh price, amenities and safety. Having every agent score every pooled property was not tried.

Worse rank of the top choice in 21: the same cause for properties listed by one agent only; otherwise the risk agent's synthetic host flags (the benchmark seeds host history from `app.agents.seed_features`, which the labelers could not see) lowered the safety score of the top choice, or it was outscored on value.

The auditor changed no recommendation in any of the 50 debates, so the configurations with and without it score the same. Since #165 the pool holds only properties within the budget and with every required amenity, so the matcher scores every candidate high and the risk agent assesses at least three of five signals; one auditor vote cannot change a decision when the other three agree (see `docs/qualitative-cases.md`).

## Problems with the labels and the pool that cost the system points

- In two requests, R-009 and R-034, the adjudicated top choice is in another city (P-0053 is in Austin; the requests are for San Jose). The pool for each holds one San Jose property, which the system recommended and the score counts as wrong. 7 of the 299 relevant entries are in a different city than the request, in 4 requests; 17 of 299 miss at least one stated constraint, kept as "closest options".
- In 13 of 50 debates the recommendation is outside the adjudicated relevant set, and in all 13 it is in at least one reviewer's own top 10; in 5 of them (R-004, R-008, R-011, R-014, R-034) it is in both reviewers' lists, and in R-008 and R-034 it is reviewer A's first choice. The adjudication is stricter than either reviewer (for example one relevant place only in R-008, R-011 and R-039), which lowers every system's score. Re-adjudicating these would raise the systems' numbers; the debate-against-baseline gap would need re-checking.
- `neighborhood` and `outdoor_access` have no column in the property database, so the system cannot see them; the labels can. Requests such as "trail access" (R-009, R-014, R-034, R-039) cannot be matched on it; the parser also does not record it (`outdoor_access` is dropped from `requirements`).
- The parser records no `soft_preferences` for "best-rated" (R-015) or the other soft wishes the dataset names in `sort_preference`.

## Disagreement over the 50 debates (R-7.14)

Computed from the stored round 1 and round 2 messages of `runs/main`: the chair recorded a disagreement challenge in 50 of 50 debates (mean disagreement score 0.555; the three analysts had on average 2.44 different first choices), and 28 of 50 debates had at least one vote that was not KEEP (the auditor's) and a dissent note in the final result. The debates do not all end in unanimous agreement, although the final recommendation is the consolidated leader in every one (CONSENSUS 50 of 50).

## B2: reflection on and off (`reflection-comparison-50.json`)

Precision, recall and the rank of the top choice are identical with reflection on and off for every configuration, and no recommendation or ranking changed. The matcher's and the risk agent's reflection kept their ranking (KEEP) in all 50 debates in both runs' logs. Median debate latency was 189.5 ms with reflection on and 196 ms with it off. Since #165 the pool holds nothing the checks would remove (see `docs/evidence/S16/b2/README.md`), so reflection could not show a benefit on this benchmark.

## B4: value-v1 and value-v2 (`value-v2-comparison-50.json`)

| | Precision@10 | Recall@10 | Mean rank of the top choice |
|---|---|---|---|
| Filter-count baseline | 0.492 | 0.815 | 31.32 |
| Debate with value-v1 | 0.476 | 0.797 | 31.74 |
| Debate with value-v2 | 0.476 | 0.797 | 31.74 |

value-v2 changes no precision or recall. The rank of the top choice improves by one place in three requests (R-013, R-031, R-043) and worsens by one place in three (R-023, R-040, R-048): no net change. Three recommendations changed, each to a cheaper property (R-008, R-015, R-048). The auditor's unrequested-factor objections fell from 12 debates to 9. Decision: value-v2 is not promoted. It does not help against the human labels and the debate stays below the baseline; the change that would help is the consolidation fix above. value-v1 stays ACTIVE.

## Files

`runs/{main,reflection-off,value-v2}/` (four configuration files and `run-log.json` each), `metrics/{main,reflection-off,value-v2}/` (`metrics.csv`, `metrics.json`), `reflection-comparison-50.json`, `value-v2-comparison-50.json`, `b5-cases-1-3.json` (the stored messages of the three "system was wrong" cases).
