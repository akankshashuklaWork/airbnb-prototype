# B4: one version change from recorded feedback

## The feedback

The D9 approval study (`docs/evidence/S15/d9-approval-study/approvals.csv`, one reviewer, 35 recommendations, San Jose) is the recorded feedback. The system's own `feedback` and `approvals` collections were empty on 2026-11-30.

Used: rows 17 to 35, where the reviewer checked each recommendation against the request before deciding. 10 of the 19 were rejected. Every reason names something the guest asked for: a missing requested amenity in 7 (rows 19, 22, 23, 27, 28, 29, 35) and a price over the budget in 4 (rows 18, 20, 22, 32; row 22 has both). No rejection mentions an amenity the guest did not ask for (approvals carry no reason).

Rejected as unreliable: rows 1 to 16. All 16 were approved without checking the recommendation against the request, and the check made later found a mismatch in 10 of them (over budget or a missing requested amenity). An approval given without looking says nothing about whether the recommendation was right, so these rows were not used.

## The change

Since #165 the AI pool holds only properties within the budget and with every required amenity, so the matcher's price and amenity factors are 1 for every candidate and no matcher weight changes a ranking. The candidate is therefore a value agent version.

`evaluation/versions/value-v2.json`: `amenity_extras` from 0.30 to 0.20. This factor rewards amenities the guest did not request, which D9 shows guests do not judge by. The weights must add up to 1, so the 0.10 moves to `rating_price_ratio` (0.50 to 0.60), the factor that rewards price relative to rating, in line with the over-budget rejections. `review_confidence` is unchanged.

## How a candidate is measured before promotion

The agents use the ACTIVE version from `agent_versions`, and a version can only be promoted once its record holds an evaluation, so a candidate could not be measured on the live stack. `AI_EVALUATE_VERSION=PATH` (read by the matcher and value agents at startup) makes the agent named in that file use its weights instead of the ACTIVE version, for an evaluation stack only. The file is checked like a registry record (exact factor names, each 0 to 1, adding up to 1) and a bad file stops the agent. The agent logs a warning, and every opinion stores the version it used, so a trace shows `value-v2`. Nothing is written to the registry.

## Before and after on the 50 benchmark requests

Run on 2026-11-30 (UTC) on one laptop, full local stack on main, benchmark MySQL from B3, reflection on, Ollama not running. `benchmark_run` once as is (`value-v1`, ACTIVE) and once with `AI_EVALUATE_VERSION=evaluation/versions/value-v2.json`, then `python -m app.harness.version_compare --before BEFORE --after AFTER` (`comparison-50.json`; the rankings are not kept, because they were made before the labels). The comparison checks that every debate of each run used one value version.

| | value-v1 | value-v2 |
|---|---|---|
| Debates finished, errors | 50, 0 | 50, 0 |
| Outcomes | CONSENSUS 50 | CONSENSUS 50 |
| Approval check (city, guests, budget, every required amenity) | 50 of 50 | 50 of 50 |
| Debates where the auditor found an unrequested factor decided the leader | 12 | 9 |
| Of those, debates where `amenity_extras` was such a factor | 7 | 7 |
| Latency median, 95th percentile (ms) | 175, 315 | 188.5, 356 |
| Recommendation changed | | 3 of 50 |
| Ranking changed, debate with and without the auditor | | 20 of 50 each |
| Ranking changed, baseline and single-agent matching | | 0 (the value agent is not part of them) |

The three changed recommendations all moved to a cheaper property: R-008 from $257.52 (rating 4.9) to $182.90 (4.3), R-015 from $90.47 (3.6) to $75.03 (4.6), and R-048 from $138.99 (4.9) to $83.03 (4.0). The auditor's unrequested-factor objections fell from 12 debates to 9, but extra amenities still decided the leader in 7 debates in both runs (R-008 and R-048 left that list, R-015 and R-023 joined it). The latency difference is one run each and is not claimed as an effect.

## Decision

value-v2 is not promoted. The guide asks to promote only if the change helps, and whether these cheaper picks are better for the guest is what precision, recall and the rank of the human top choice measure, against the adjudicated labels, which do not exist yet. Without them the measured effect is mixed: fewer unrequested-factor objections, no change in how often extra amenities decide the leader, and one of three changed picks (R-015) is both cheaper and better rated while the other two trade rating for price. value-v1 stays ACTIVE, so there is nothing to roll back.

When the labels and the adjudication are committed: repeat both runs (a run has to start after the adjudication), score each with `python -m evaluation.runner --runs-dir FOLDER --output-dir RESULTS`, which also scores the filter-count baseline, add value-v2 to `agent_versions` as a CANDIDATE with the three results as its `evaluation`, and promote it through `POST /ai/versions/value-v2/promote` only if it beats value-v1; `previous_version_id` then keeps value-v1 for rollback.

Tests: `tests/test_version_evaluation.py`, 7 tests. Each of these deliberate breaks made one fail: the file's version given to every agent, a file whose weights do not add up to 1 accepted, and every unrequested factor counted as `amenity_extras`.

## Precision, recall and rank

Re-run after D1's adjudication: `docs/evidence/S16/benchmark-final/` (`value-v2-comparison-50.json`). value-v2 leaves precision (0.476) and recall (0.797) unchanged; the rank of the top choice improves by one place in three requests and worsens by one in three, no net change; both versions stay below the filter-count baseline (0.492, 0.815, 31.32). value-v2 is not promoted; the reasons are there.
