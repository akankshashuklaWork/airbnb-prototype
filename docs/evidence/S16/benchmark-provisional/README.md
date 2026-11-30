> **SUPERSEDED by `docs/evidence/S16/benchmark-final/`.** These runs were scored against a rule-made provisional adjudication. They are kept as the record of the first run; use the `benchmark-final` numbers.

# The 50-request benchmark against provisional labels (B3, with B2 and B4)

**These numbers are provisional.** The adjudication used here (`labels/adjudication.json`) is not D1's adjudication. It was made by a fixed rule from the two label sets, with no human judgment: the relevant set of a request is the properties both reviewers put in their top 10 (if none, each reviewer's top choice), and the top choice is the shared first choice when both agree, otherwise the relevant property with the lowest sum of ranks across both reviewers. Its `adjudicator_id` says so. Reviewer A's labels (`labels/reviewer_a.json`) come from C's C1 workbook, which marks every row "Reviewed (AI-assisted)": they started from an AI draft and are not an independent human pass. When D1's adjudication exists, the runs are made again after its timestamp and these tables are replaced.

## What was run

On 2026-11-30 (UTC), one laptop, full local stack (Kafka, MongoDB, the benchmark MySQL from B3 part 1, every agent as its own process), Ollama turned off so the parser used its rules (they read all 50 prompts exactly as the dataset's constraints), each prompt sent with the same stay appended. `python -m app.harness.benchmark_run`, three times, each starting after the adjudication's timestamp:

| Run | Setting | Started (UTC) | Debates finished, errors | Missing agents | Replays matching the stored decision |
|---|---|---|---|---|---|
| `runs/main` | reflection on, value-v1 | 11:07:06 | 50, 0 | none | 50 of 50 |
| `runs/reflection-off` | `AI_REFLECTION=off`, value-v1 | 11:08:27 | 50, 0 | none | 50 of 50 |
| `runs/value-v2` | reflection on, `AI_EVALUATE_VERSION=evaluation/versions/value-v2.json` | 11:10:00 | 50, 0 | none | 50 of 50 |

Each folder has the four configuration files and `run-log.json` (per request: text sent, task_id, trace_id, latency, outcome, agent versions, reflection, replay check). Scored with `python -m evaluation.runner --labels-dir labels --runs-dir runs/RUN --output-dir metrics/RUN`; running it again gives the same tables.

## B3: results (`metrics/main`)

| Configuration | Precision@10 | Recall@10 | Mean rank of the top choice | Top choice missed |
|---|---|---|---|---|
| Human ceiling | 0.428 | 0.990 | 4.93 | 1% |
| Filter-count baseline | 0.306 | 0.707 | 11.90 | 4% |
| Single-agent matching | 0.306 | 0.707 | 22.88 | 10% |
| Full debate without the auditor | 0.288 | 0.657 | 12.40 | 4% |
| Full debate with the auditor | 0.288 | 0.657 | 12.40 | 4% |

Per category (precision, mean rank), baseline against the debate with the auditor: budget 0.40, 3.1 against 0.34, 5.0; city visit 0.26, 7.0 against 0.27, 7.3; family 0.37, 22.3 against 0.35, 22.2; outdoors 0.25, 23.5 against 0.23, 23.4; work trip 0.25, 3.6 against 0.25, 4.1. `metrics/main/metrics.csv` has every row.

How to read the ceiling: under the provisional rule the relevant set is the overlap of the two reviewers' lists, so each reviewer's list contains all of it and recall is close to 1 by construction. The ceiling's precision (0.428) is the average size of that overlap divided by ten; it is not a measure of human agreement that a real adjudication would give.

Single-agent matching puts the same ten properties first as the baseline in 49 of 50 requests (both end up ordered by rating, since every pooled property meets every filter after #165; in R-016 two properties tie at 3.9 in tenth place and the two break the tie differently), so precision and recall are equal; its rank is worse because the matcher lists only its top 10, so a top choice below tenth place counts as missed (rank 201).

## B3: every case where the debate does not beat the baseline

The debate does not beat the baseline overall. Precision is lower in 9 requests, higher in 1 and equal in 40; the rank of the top choice is worse in 20, better in 13 and equal in 17.

Equal precision in 40: 35 requests have at most ten properties in the pool, so every configuration lists the same properties and only the order can differ; in 5 of the 15 larger pools the first ten are the same set.

Lower precision in 9 (R-005, R-007, R-015, R-022, R-024, R-029, R-040, R-045, R-046), one cause in all of them: each agent publishes only its top 10, and the chair's consolidated ranking averages the three agents' scores counting a property an agent did not list as 0. In pools larger than ten, a property that only the matcher listed (highly rated) gets about a third of its score and falls out of the debate's top ten, while properties both the value and the risk agents listed rise. The relevant properties pushed out were P-0008 and P-0123 (R-005), P-0100 (R-007, R-015, R-029), P-0078 (R-022), P-0174 (R-024), P-0040 and P-0135 (R-040), P-0106 (R-045) and P-0110 and P-0065 (R-046), each listed only by the matcher with a score of 0.92 to 1.0. The fix is for the agents to score every pooled property, or for the chair to average only over the agents that scored a property.

Worse rank of the top choice in 20:

| Cause | Requests |
|---|---|
| The risk agent flagged the top choice's host, so it scored 0.6 to 0.8 on safety while others scored 1.0 | R-001, R-007, R-013, R-014, R-020, R-023, R-026, R-028, R-043, R-044, R-048, R-050 |
| The top choice was missing from the value or risk agent's top 10 (the cause above) | R-005, R-015, R-024, R-030, R-045, R-046 |
| Listed by every agent with no flags, but outscored on value or safety | R-002, R-016 |

The risk flags come from the synthetic host history the benchmark seeds (`app.agents.seed_features`); the reviewers labeled from the pool file, which has no host history. So in these 12 requests the debate and the labels judge on different evidence, and the debate is penalized for a signal the labels could not see.

The auditor changed no recommendation in any of the 50 debates (`auditor_changed_recommendation` false in every entry), so the configurations with and without it score the same. It objected in several (cases 2 and 3 in `docs/qualitative-cases.md`) and was outvoted 3 to 1 each time.

## B2: reflection on and off (`metrics/main`, `metrics/reflection-off`)

Precision, recall and the rank of the top choice are identical with reflection on and off for every configuration. The matcher's and the risk agent's reflection kept their ranking in all 50 debates in the run with it on, so the published opinions were the same. Since #165 the pool holds nothing the checks would remove (see `docs/evidence/S16/b2/README.md`). Median debate latency was 239 ms with reflection on and 361.5 ms with it off; the run with it off started right after a restart of the stack, one run each, so this is not claimed as an effect of reflection.

## B4: value-v1, value-v2 and the baseline (`metrics/main`, `metrics/value-v2`)

| | Precision@10 | Recall@10 | Mean rank of the top choice |
|---|---|---|---|
| Filter-count baseline | 0.306 | 0.707 | 11.90 |
| Debate with value-v1 | 0.288 | 0.657 | 12.40 |
| Debate with value-v2 | 0.288 | 0.657 | 12.32 |

value-v2 changes no precision or recall and improves the rank of the top choice by 0.08 on average: better in 5 requests (R-005, R-006, R-013, R-031, R-043), worse in 2 (R-040, R-045), each by one place. Both versions stay below the baseline. Decision: value-v2 is not promoted. The gain is one place in five requests, it is measured against provisional labels, and it does not lift the debate above the baseline; the change that would is the consolidation fix above, not this weight. value-v1 stays ACTIVE. With D1's adjudication the comparison is repeated before deciding again.
