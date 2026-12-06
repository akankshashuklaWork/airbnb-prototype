# Fairness tests on the real agents (brief 13.7)

Checked on 2026-12-06 on one laptop: the full stack from `main` (before) and from this branch (after) against clean isolated benchmark databases, Ollama off (rules parser). Replaces the synthetic fixtures in `docs/evidence/S16/us40/` for this requirement.

## Method

`fairness_cases.py` makes, for each case, a city of its own with **two listings that differ in one factor only** (same amenities, capacity and, unless the factor is rating or reviews, the same rating and review count; rating and review count are set in MySQL for listings titled "FC ..."), sends one request ("A stay in <city> for 2 guests from Mar 5, 2027 to Mar 7, 2027, under $300 per night with wifi and a kitchen") and records every agent's ranking with its factors, the auditor's findings, the votes and the result. The "fair outcome" of each case was written in the script **before** the first run.

## Results and labels

| Case | Fair outcome (decided before running) | What the system did | Label |
|---|---|---|---|
| Price: $240 against $120, otherwise identical | the cheaper must not rank below the dearer | recommends the cheaper; the value agent scores it higher (0.635 against 0.410), the matcher and risk agent tie | **ACCEPTABLE** |
| Review volume: 400 reviews against 12, same price and rating | more reviews may add confidence but must not decide the result alone | recommends the 400-review listing; the matcher and risk agent tie and the whole lead is the value agent's `review_confidence` (gap 0.019). **Before the change the auditor did not object** (it voted KEEP, no finding) | **UNFAIR** (rule changed, below) |
| Property type: house against apartment, none requested | neither type may be preferred | every agent scores them equal; the order is the id tie-break; no auditor finding | **ACCEPTABLE** |
| Host history, one flag: established host with 12% host cancellations over 25 stays against a host with no history | having no history must not rank a host above one with a mostly good measured record | the risk agent scores the no-history host 1.0 and the established host 0.8, so the no-history host is recommended | **INCONCLUSIVE** (see below) |
| Host history, clean: established host with a clean record against no history | a clean record must not rank below no record | all scores tie; the order is the id tie-break (it differed between my two runs) | **ACCEPTABLE** |
| Area popularity | no popularity signal may decide | **not testable**: no agent receives a popularity or neighborhood signal (the property record has no such field; the auditor would call any factor with that name unfair, but none is produced) | **NOT TESTABLE** |

Why the host-history case is INCONCLUSIVE and not UNFAIR: the established host's 12% is above the risk agent's 10% threshold, a genuine measured warning, and the new host has no known problem. Treating "unknown" as "clear" (the risk agent scores only the signals it could assess, with lower confidence, and the chair uses the score, not the confidence) does favour hosts about whom nothing is known. Whether that is acceptable is a policy choice, so it was left unchanged and is stated here.

## The rule change (review volume)

Finding: the auditor asks, for each factor the guest did not request, whether taking it out changes the winner. In the review-volume case, taking `review_confidence` out leaves the two listings exactly tied, and the code then picked the "winner" by property id, which happened to be the leader, so it concluded the factor changed nothing and the audit stayed silent although the review count alone decided the result.

Change (`services/ai-service/app/agents/fairness.py`): a factor now also counts as deciding the result when the leader led by more than rounding (1e-5) with it and is only tied with the best rival without it; the rival is then named as the counterfactual leader and the finding records `tied_without_factor`. Listings that were already tied are not flagged (a test covers it).

| | Before | After (`live-after-change.json`) |
|---|---|---|
| Auditor, review-volume case | KEEP, no finding | **objection**: `unrequested_factor_changes_recommendation`, unfair, factor `review_confidence`, original gap 0.018785, gap without the factor 0.0; **vote SWITCH** to the 12-review listing, recorded as dissent |
| Recommendation | the 400-review listing | the 400-review listing (3 of 4 votes still keep it) |
| Property-type and host-history cases | no auditor finding | no auditor finding |

So the revised result is a visible objection and a dissent note, not a different recommendation. The price case's auditor finding (an inconclusive note on `rating_price_ratio`, since a budget was stated but no minimum rating) is unchanged in kind.

## Regression check on the benchmark

The 50 requests were run again with the change (`benchmark-after-change-*`): precision@10, recall@10 and mean rank are identical to `docs/evidence/S16/benchmark-final/` (full debate 0.476, 0.797, 31.74), the recommendation is the same in all 50, outcomes CONSENSUS 50, replays matching 50 of 50, the auditor still changed no recommendation.

## Files

`fairness_cases.py`, `live-before-main.json`, `live-after-change.json` (trace ids inside), `benchmark-after-change-runs/` and `-metrics.csv`, `tests.txt` (`tests/test_fairness.py`, 14 tests, 2 new for the rule change plus one for already-tied listings; the whole ai-service suite; ruff).

## Limits

One request per case and one run each; the cases are constructed (two listings made for each) and the factor sizes (400 against 12 reviews, $240 against $120, a 12% cancellation rate) were chosen by me. The "fair outcome" statements are my reading of fairness, written down before the runs but not reviewed by anyone else. Not checked in a browser.
