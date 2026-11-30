# D9: human approval study (brief 7.3.2, R-7.21)

Date: 2026-11-29. Reviewer: Shrusti Shetty (one person). Stack: latest main, run locally with `make up`, `make services-up`
(ai-service, recorder, watchdog and the seven agents), the frontend on `localhost:5173`, Ollama with `qwen3:8b`.

## What was done

35 natural-language requests were sent to the assistant as a logged-in guest. For each one the reviewer opened the
recommendation in the app and clicked Approve, Edit or Reject on the task page. The decisions below were read back
from MongoDB (`rental_mongo.approvals`); nothing was entered by script. A helper submitted the request texts and
listed the links; it did not make any decision.

## Results

| Decision | All 35 | Rows 17 to 35 (checked first) |
|---|---|---|
| Approved as is | 25 (71%) | 9 (47%) |
| Edited | 0 | 0 |
| Rejected | 10 (29%) | 10 (53%) |

Rows 1 to 16 were approved without checking the price or amenities first. A later check found that 6 of them were over
the requested budget (rows 6, 7, 9, 12, 14, 16) and 5 were missing a requested amenity (rows 3, 5, 8, 15, 16). From
row 17 the reviewer checked price, capacity and the requested amenity before deciding. In those 19 rows every
rejection matches a mismatch (over budget, or a missing amenity), and every approval had none. Details per row are in
`approvals.csv` (`checked_before_deciding`, `mismatch_found_by_check`).

## Finding

The recommendations often ignore the guest's budget and requested amenities: the candidate pool is filtered by city,
dates and guest count only, so a place over budget or without parking can still be ranked first.

## Limitations

- One reviewer, not two. Reject reasons typed in the app were not found in the exported records; the
  `mismatch_found_by_check` column is the checker's factual comparison, not the reviewer's words.
- All requests use one city (San Jose, 17 listings, mostly test data) and one date range (2026-12-12 to 2026-12-15),
  because other cities and dates in the local database returned an empty candidate pool.
- The model took longer than the parser's 8 second limit on this laptop, so every request was parsed by the
  deterministic rules ("AI parsing was unavailable").
- The risk agent timed out on the tested requests, so recommendations were marked partial.
- Everything ran on one laptop together with all services and databases.

## Files

- `approvals.csv`: one row per request: text, task id, recommended property, its nightly price, the budget asked,
  the decision, and whether the place matched the request.
