# The 50-request benchmark against the new labels, 2026-12-06

Replaces `docs/evidence/S16/benchmark-final/` as the numbers to quote. That folder was scored against the AI-assisted reviewer A and an adjudication by reviewer B. These runs are scored against `evaluation/labels/` as committed in #223: `reviewer_a.json` is the independent human pass by `PA` (2026-12-06T23:09:29Z), `reviewer_b.json` is `shrusti`, and `adjudication.json` is by `akanksha shukla` (2026-12-06T23:52:13Z). Who made each file and how, with what can and cannot be said about independence, is in `evaluation/labels/README.md`. Every run below started after the adjudication.

## What was run

One laptop, the full local stack started from `main` at the labels commit (`41e9bb9`, which includes #220 to #222; every agent its own process), the benchmark MySQL on port 3317 (a new volume: the old one held 70 stray listings, which the seed script refuses), a MongoDB database of its own (`MONGO_DB=rental_benchmark`) and Redis database 5, so the dev data was not touched. Ollama was not running, so the parser used its rules in all 50 debates of every run. Each prompt was sent with the same stay appended ("The stay is from 2027-03-10 to 2027-03-13."). `python -m app.harness.benchmark_run`, three times, the stack restarted between runs:

| Run | Setting | Started (UTC) | Debates finished, errors | Replays matching the stored decision | Auditor changed the recommendation |
|---|---|---|---|---|---|
| `runs/main` | reflection on, value-v1 | 2026-12-06 23:59:00 | 50, 0 | 50 of 50 | 0 of 50 |
| `runs/reflection-off` | `AI_REFLECTION=off`, value-v1 | 2026-12-07 00:00:54 | 50, 0 | 50 of 50 | 0 of 50 |
| `runs/value-v2` | reflection on, `AI_EVALUATE_VERSION=evaluation/versions/value-v2.json` | 2026-12-07 00:02:39 | 50, 0 | 50 of 50 | 0 of 50 |

Scoring: `python -m evaluation.runner --labels-dir evaluation/labels --runs-dir runs/RUN --output-dir metrics/RUN`. The `main` run's four configuration files are also in `evaluation/raw-runs/`, and `evaluation/results/` is identical to `metrics/main` (also written to the dev MongoDB with `--persist-mongo`, so the AI dashboard shows these numbers).

## Results (`metrics/main`)

| Configuration | Precision@10 | Recall@10 | Mean rank of the top choice | Top choice missed |
|---|---|---|---|---|
| Human "ceiling" (each reviewer against the adjudication) | 0.449 | 0.754 | 52.18 | 25% |
| Filter-count baseline | 0.578 | 0.932 | 10.2 | 4% |
| Single-agent matching | 0.580 | 0.934 | 14.06 | 6% |
| Full debate without the auditor | 0.540 | 0.889 | 11.7 | 4% |
| Full debate with the auditor | 0.540 | 0.889 | 11.7 | 4% |

By category, baseline against the debate with the auditor (precision, mean rank): budget 0.83, 1.3 against 0.68, 4.3; city visit 0.66, 4.6 against 0.66, 5.3; family 0.67, 1.1 against 0.64, 2.5; outdoors 0.17, 42.5 against 0.16, 43.4; work trip 0.56, 1.5 against 0.56, 3.0.

**The debate still does not beat the baseline.** Precision is lower in 9 requests (R-005, R-007, R-015, R-022, R-029, R-030, R-040, R-045, R-046), higher in 1 (R-006) and equal in 40. The rank of the top choice is worse in 26, better in 7 and equal in 17. The debate misses the top choice in 2 requests (R-009, R-034), the baseline in 2. This is the same direction as in `benchmark-final` (8 lower, 4 higher), so the conclusion does not depend on which labels are used.

## Why every number moved, and what that does and does not mean

All five rows moved a lot against `benchmark-final` (baseline precision 0.492 to 0.578, recall 0.815 to 0.932, mean rank 31.3 to 10.2; the ceiling recall 0.779 to 0.754, mean rank 12.2 to 52.2). Do not compare the two tables as if only the systems changed; the labels changed.

- The new adjudication has about the same number of relevant listings per request as the old one (6.1 against 6.0 on average) and the same relevant set in 23 of 50 requests, but the same top choice in only 13 of 50.
- 47 of the 50 new relevant sets are a subset of "listings in either reviewer's top ten that meet the request's stated limits" (budget, guests, named amenities, city). Since #165 the system's candidate pool holds only listings that meet the budget, required amenities and minimum rating. A label set that follows the stated limits therefore sits inside what the systems can return, which is the likely reason the systems score higher and why the baseline (search order inside that pool) does so well. The old adjudication kept closer options that missed a limit, which a filtered pool cannot return.
- The "ceiling" fell because each reviewer's own top ten contains listings the adjudicator did not keep, probably because reviewers had to rank 10 listings even where fewer than 10 met every limit (not checked). It is still not an upper bound.
- This reading is from the label files and the pool rule; it was not tested by changing either.

## B2 and B4 (`reflection-comparison-50.json`, `value-v2-comparison-50.json`)

- Reflection on against off: no recommendation changed and no ranking changed in any configuration; `metrics/reflection-off/metrics.csv` is identical to `metrics/main/metrics.csv`. The reflection check does not show up on these 50 requests; its live effect is in `docs/evidence/S16/reflection-live-case-20261206/`.
- value-v2 against value-v1: three recommendations changed (R-008, R-015, R-048), the debate's ranking changed in 20 requests, precision and recall are unchanged, and the top choice's rank moved by one place in four requests (R-008 and R-013 worse, R-042 and R-043 better), so the family mean rank goes 2.5 to 2.4 and the work-trip mean rank 3.0 to 3.1. No net improvement.

## Not final

- Reviewer, adjudicator and system builders are all members of the project team. The two reviewers and the adjudicator worked from different files, but this is not an outside evaluation.
- The adjudication file's notes mostly share one wording and its relevant sets mostly equal the stated-limits rule (see `evaluation/labels/README.md`). The adjudicator states the judgment is theirs.
- One run of each setting on one laptop, parser on its rules. Cases 1 to 3 in `docs/qualitative-cases.md` were re-selected against this adjudication (R-015, R-014, R-009; stored messages in `cases-1-3.json`).

## Files

`runs/{main,reflection-off,value-v2}/` (four configuration files and `run-log.json` each), `metrics/{main,reflection-off,value-v2}/` (`metrics.csv`, `metrics.json`), `reflection-comparison-50.json`, `value-v2-comparison-50.json`.
