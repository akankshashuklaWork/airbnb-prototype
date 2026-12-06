# D9 redo: human approval study with edits and written reasons (brief 7.3.2, R-7.21)

Date: 2026-12-05. Reviewer: Shrusti Shetty (one person). Replaces the gaps of the 2026-11-29 study in
`../d9-approval-study/` (0 edited, reasons not exported, one city). Gap-analysis to-do #2.

## Setup

- `main` at 8891cc0 (after #193 to #201), local stack: `make up`, `make topics`, `make services-up`, frontend on
  `localhost:5173`. Demo data from `make seed-demo SEED_ARGS="--retire-test-listings"` (#200): 32 listings in 6 cities.
- Ollama was not running, so every request was parsed by the deterministic rules ("AI parsing was unavailable").
  The request wording below is the format those rules read (city after "in", dates with the year).

## What was done

1. `scripts/d9b_submit.py` sent 42 requests as one logged-in guest (6 cities, 1 to 6 guests, budgets $80 to $550,
   one to two required amenities, dates in February to April 2027) and listed a link to each task.
   35 returned a recommendation. 7 returned no place; for each of those no listing in the seed meets every hard
   constraint, so an empty result is correct.
2. `scripts/d9b_check.py` built a fact sheet comparing each recommendation with its request (city, guest count,
   nightly price against budget, every requested amenity, rating) and showing the runner-up the agents reported.
   It decides nothing.
3. The reviewer opened each task page in the app and clicked Approve, Edit or Reject, typing the edit or the reason
   herself. Nothing was decided by script.
4. `scripts/d9b_results.py` read the decisions back from MongoDB (`rental_mongo.approvals`, including the `fields`
   the app stores: `edited_text`, `note`, `reason_category`, `reason`). Rows with the trace_id of each debate are in
   `approvals.csv`.

## Results

| Decision | Count | Share |
|---|---|---|
| Approved as is | 23 | 66% |
| Edited | 5 | 14% |
| Rejected | 7 | 20% |
| Total | 35 | |

Rejection categories: BAD_EXPLANATION 2, SAFETY_CONCERN 2, OTHER 2, MISSED_CONSTRAINT 1. Every rejection has a
category and a written reason. The 5 edits carry the reviewer's reasoning in the edited recommendation text; the
optional "reason for your edit" box was left empty on all 5.

## Findings

- **Hard constraints are now met.** All 35 recommendations matched city, guest count, budget and every requested
  amenity. On 2026-11-29, 11 of 35 broke the budget or missed an amenity; the changes are the candidate pool now
  filtering on budget, required amenities and minimum rating (#165) and clean seed data (#200).
- **The risk agent's "no history" notes cost trust.** 3 of 7 rejections (rows 8, 16, 24) and 3 of 5 edits
  (rows 14, 18, 29) quote the risk agent saying there is not enough host or review history (row 31 quotes the
  auditor's "evidence is inconclusive" text instead), although the seeded
  listings have reviews (103 written by the seed). The risk agent reads `property_features`, which the demo seed does
  not compute (gap analysis: risk features are synthetic); since #194 it scores such a property and says the data is
  missing instead of failing. Correct picks were turned down because of this message.
- **A better runner-up drives the other rejections and edits.** Rows 30 and 32 were rejected, and row 34 edited,
  where the reported alternative also matched and was cheaper or rated higher.

## Limitations

- One reviewer, not two.
- The 35 decisions were recorded within about 26 minutes (median 19 seconds between decisions; 12 gaps under
  10 seconds).
- Several written reasons are wholly or mostly the app's own text pasted back (rows 8, 14, 16, 18, 24, 29, 31),
  and others are very short (rows 3, 30, 32, 34).
- The 5 "edits" hold a comment about the recommendation, not a rewritten recommendation.
- Two recorded reasons do not match the fact sheet: row 2 (edit says a cheaper option exists; no alternative was
  reported and $64 was the lowest price in the city) and row 3 (rejected as missing requirements; the condo met all
  of them). They are kept as recorded; decisions cannot be changed after submission.
- Rules parser only (no LLM), one laptop running every service, seed data rather than real listings.

## Files

- `approvals.csv`: one row per decision: request, task_id, trace_id, recommended property, price and budget, fact
  check, runner-up, decision, category, reason, edited text, time.
- `scripts/`: the three helpers above (submit, fact sheet, read-back). They read `.run/d9b_links.html`, which is
  git-ignored.
