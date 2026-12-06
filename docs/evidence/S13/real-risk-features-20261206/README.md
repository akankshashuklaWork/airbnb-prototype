# The risk agent reads real host and review history (brief 7.1, US-27)

Checked on 2026-12-06 on one laptop: the full stack from this branch against the isolated benchmark databases (MySQL 3317, MongoDB `rental_benchmark`), the new `ai-features` worker started with `FEATURES_OFFSET_RESET=latest` so it ignored the dev events already in Kafka.

## The problem

The Review and Risk Agent looks for repeated host cancellations, cleanliness complaints, an unresponsive host, missing amenities and unusual prices. Its input, `property_features`, was filled by `seed_features.py` with synthetic numbers derived from a hash of the property id: nothing computed anything from bookings or reviews. In the approval study, good recommendations were rejected over the resulting "no host or review history" message.

## What changed

A new worker, `ai-features` (`python -m app.features.run`, started by `scripts/run_services.sh`), consumes `booking.pending`, `booking.approved`, `booking.declined`, `booking.cancelled` and `review.created`. Each event is stored as a small fact keyed by its reservation or review id (an upsert, so redelivered or out-of-order events change nothing twice) and the figures are recomputed from the facts:

| Signal | Computed as |
|---|---|
| `host_cancel_rate`, `host_stay_count` | confirmed stays the host later cancelled, over stays that reached CONFIRMED |
| `response_time`, `response_rate`, `response_sample_count` | minutes from request to the host's approve or decline, over replies made by hand (not instant book, not a system decline); the rate counts replies within 24 hours over replies plus requests left waiting more than 24 hours |
| `cleanliness_complaint_rate`, `cleanliness_review_count` | reviews whose text complains (a word list, with "not dirty" and "very clean" excluded) or whose cleanliness score is 1 or 2 |

The review text and score come from the review service's public `POST /reviews/get`, the only call the worker makes. The worker replaces `synthetic-seed` documents and never touches a document from another source. The risk agent now treats fewer than 5 host responses as "not enough data" (before, response figures had no minimum); the cancellation and cleanliness minimums of 5 were already there. A host with no history still gets "not enough data", not a made-up number.

## Evidence

| File | What it is |
|---|---|
| `scenario.py` | drives one host's history through the real APIs, then asks the risk agent: 8 booking requests, 5 approved, 1 declined, 2 left pending, 2 confirmed stays cancelled by the host; 6 past stays reviewed (2 complaining about cleanliness); a second host with no history in the same city |
| `live-run.txt` | its output: the computed document (`host_stay_count` 5, `host_cancel_rate` 0.4, `cleanliness_review_count` 6, `cleanliness_complaint_rate` 0.3333, `response_sample_count` 6, `response_rate` 100, `source` "computed-from-events") and the risk agent's opinion: the host with history is flagged "Cancellation rate is 40.0% across 5 host stays" and "Complaint rate is 33.3% across 6 cleanliness reviews"; the host with no history shows "not enough data" on all three history signals |
| `worker-log-tail.txt` | the worker's step log (each event processed once, no errors) |
| `tests.txt` | `tests/test_features.py` (18 tests, including one on a real MongoDB), the whole ai-service suite and ruff |

## Limits

- In this run the debate still recommended the host with the flagged history: the risk agent ranked the no-history listing first, but the other agents did not move, and the chair keeps the leader unless safety falls below 0.5. The flags appear under the recommendation's risks.
- Only events Kafka still holds can be replayed into a new database; older history is not rebuilt. The demo seed makes few bookings, so most seeded hosts will show "not enough data" until they have 5 stays or responses.
- The complaint word list is deliberately plain; it will miss unusual wording. The structured cleanliness score covers reviews that give one.
- The pre-existing `risk.py` contains two copies of the same functions (the later one wins); both were changed the same way and the duplication was not removed.
- Not checked in a browser, and not run on the dev databases (the isolated benchmark databases were used).
