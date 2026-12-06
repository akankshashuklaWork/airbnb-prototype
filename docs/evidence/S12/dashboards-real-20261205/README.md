# Dashboards on real data (2026-12-05)

Gap-analysis to-do #13 (brief section 8): capture the AI dashboard with precision@10 and recall@10 after #198,
and the host dashboard against the real services (not a mocked API) now that property views are recorded (#201).

## Setup

- `main` at 8891cc0 (after #193 to #201), local stack: `make up`, `make topics`, `make services-up` (27 processes),
  frontend `npm run dev` on localhost:5173.
- Demo data: `make seed-demo SEED_ARGS="--retire-test-listings"` (157 test listings retired; 6 hosts, 8 guests,
  32 listings, 103 reviews, 4 booking requests; ratings applied to 32 of 32 listings).
- Benchmark summary loaded into local MongoDB:
  `MONGO_URL=mongodb://127.0.0.1:27017 MONGO_DB=rental_mongo .venv/bin/python -m evaluation.runner --output-dir /tmp/eval-out --persist-mongo`
  (re-scores the committed raw runs; nothing in `evaluation/` changed).
- Before the screenshots, one full demo flow was run in the browser on the seed: guest search, AI debate,
  approve, "View and book this place", booking request, host approval.

## Captures

| File | Page | What it shows |
|---|---|---|
| `ai-dashboard-precision-recall.png` | `/ops/ai`, period "Last 7 days" | Precision at 10 **0.48**, recall at 10 **0.8** (benchmark summary, stored values 0.476 and 0.797), plus the publication timeline, votes and guest decisions from stored debate messages |
| `host-dashboard-portfolio-activity.png` | `/host`, signed in as a seeded demo host, period "Last 30 days" | Occupancy 20%, average nightly price $186.50, cancellations 0, average and median response time 1.69 min, views to requests 100% (4 views, 4 requests), requests to approvals 25% (1 approved), revenue and review-rating charts |

## Notes for the reader

- The host dashboard numbers come from the running services and MySQL/MongoDB, not a mocked API. Views are only
  recorded since #201, so the 4 views are from this session.
- The AI dashboard's vote bar ("Last 7 days") is 97% Abstain because the period still includes debates stored
  before #194 fixed the risk agent. The one debate run after the fix shows Keep votes from all four agents.
  Clear old debates or use a shorter period before the demo.
- Each machine (and AWS) has to run the evaluation runner with `--persist-mongo` once; without it the AI dashboard
  shows "No evaluation run recorded".
