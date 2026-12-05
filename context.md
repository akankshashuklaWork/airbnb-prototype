# Project context: what is done and what is left

Last updated 2026-12-04, on `main` at 99c7c33 (after PRs #193 to #200).
Rules for working in this repo are in `CLAUDE.md`. The detailed test pass behind this file is `docs/review-2026-12-04.md`.
Requirement-by-requirement status is in `docs/requirements-traceability.md` (113 done, 26 partly done, 1 not started).

## 1. Done

### Platform (brief sections 3 to 6, 8, 10)
- Guest and host web journeys: sign-up, search and filters, property page, save, booking request, booking status, messaging, reviews, guest and host dashboards.
- 8 FastAPI services with model and data access layers, all professor endpoint names kept. API document: `docs/api-specification.md`.
- MySQL for transactional data, MongoDB for reviews, traces and debate messages. Scripts, indexes and samples in `databases/`, justification in `docs/database-design.md`.
- Kafka: 21 topics plus 21 dead-letter topics, shared envelope validated before publish and after consume, idempotent consumers, retries with bounded backoff. Evidence in `docs/evidence/S9/`.
- Five mandatory core features (13.14): double-booking prevention, consumer failure and recovery, three concurrent debates with trace isolation, Redis invalidation with measured impact, agent timeout and partial results. Each has code, tests and evidence.

### AI layer (brief section 7)
- Parser, matcher, risk agent, fairness auditor, chair and explanation skill, talking only through Kafka (`ai.requests`, `debate.round.0/1/2`, `ai.results`).
- Plan, reflection, harness checks, versioned self-improvement, human approve / edit / reject, WebSocket stream to the UI.
- 50-request benchmark run on the live stack: full debate precision@10 0.476, recall@10 0.797; baseline 0.492 / 0.815. Evidence in `docs/evidence/S16/benchmark-final/`.
- Qualitative cases (3 wrong, 3 auditor, 1 deadlock) in `docs/qualitative-cases.md`.

### Performance (brief section 9, slide 5)
- JMeter 5.6.3 is the only load tool (Locust removed in #195). Plans in `tests/performance/jmeter/`, evidence index `docs/evidence/perf/README.md`, report `docs/performance-report.md`.
- Four-configuration comparison at 100 users (B, B+S, B+S+K, B+S+K+Other) with charts; search cache vs no cache vs no index; semantic cache hit and miss timings.

### Fixes from the 2026-12-04 test pass (all merged)

| # | Issue | PR / branch | Status |
|---|---|---|---|
| 2, 3 | Every AI request went to the DLQ; all votes Abstain | #194 `s13-risk-missing-features` | Merged, verified live |
| 4 | No "View and book" after approval; ids instead of names | `s15-approve-next-step` | Merged |
| 6 | Junk and unrated listings; demo request could not match | #200 `s16-demo-seed` (`make seed-demo`) | Merged, run locally only |
| 7 | Host typed latitude and longitude | #196 `s5-listing-form-ux` | Merged |
| 8 | No single list of pending requests for hosts | #197 `s5-host-pending-requests` (new `POST /bookings/byHost`, contract change) | Merged |
| 9 | precision@10 / recall@10 empty on `/ops/ai` | #198 `s15-eval-summary-read` | Merged; local Mongo repopulated |
| 10 | No trace IDs on booking pages; trace Latency empty | #199 `s10-trace-id-visible` | Merged |
| 11 | "SAN JOSE" casing | #196 | Merged |
| perf | JMeter evidence, Locust removed | #193, #195 | Merged |

## 2. Needs action now

| What | Why | How |
|---|---|---|
| Merge `feature/s12-property-view-events` | Host funnel still shows "Views to requests: Not available" without it; it is the only branch from this round not in `main` | Open or merge its PR (CI passes; backend jobs are skipped because it is frontend only) |
| Push and merge `feature/s0-pin-dependencies` | `constraints.txt` and the Docker `restart: unless-stopped` policy are **not on main**. Without the pins a fresh `make venv` can install fastapi 0.165.1 + OpenTelemetry 1.46.0 and every service crashes with HTTP 500 | Push from the VS Code terminal (the terminal token lacks `workflow` scope): `git push -u origin feature/s0-pin-dependencies`, then open the PR |
| Tell every owner about `POST /bookings/byHost` | Frozen-contract rule (CLAUDE.md rule 3) | Message the team with a link to #197 |
| Restart local services and the Vite dev server | New endpoint, Mongo step log and dashboard reader only load on restart | `make services-down && make services-up`, then restart `npm run dev` |
| AWS deployment | Nothing from this round has been run there | Deploy `main`, run `make seed-demo`, then `python -m evaluation.runner --persist-mongo` against the AWS Mongo |
| Update `docs/project-progress.md` | The PR template asks for it and none of the recent PRs did it | One docs PR covering #193 to #200 |

## 3. Still open (from `docs/review-2026-12-04.md`)

### High
- **Two independent human labellers (R-7.16).** The 50-request labels were not two separate human passes, so the benchmark metrics (R-7.17 to R-7.20) are only as valid as the labels. Two members must label separately, adjudicate, then rerun.
- **Check the demo request end to end on the new seed.** Brief section 11 asks for San Jose, 2 guests, under $250, parking, kitchen, rating 4.5+. The seed was built for this but the full browser run (search, AI debate, approve, book, host approve, dashboard) has not been repeated on it.
- **"No such host" on the property page.** Seeded listings now have real hosts; not rechecked in the browser. The page should also show a friendly fallback instead of a red error.

### Medium
- "AI parsing was unavailable; deterministic rules were used" on each request: parser deadline vs `qwen3:8b` latency. Try a longer deadline or `qwen3:4b` for the demo.
- Example prompts on `/assistant` return "no match"; make each one match the seed data.
- Debate rounds and the "Why not" list show raw property ids; reuse `PropertyName` from `RecommendedPlace.tsx`.
- Any signed-in guest can open `/ops` dashboards: make them admin-only, or say in the demo that they are open on purpose.
- `services/ai-service/app/agents/risk.py` defines `_load_pool` and `_load_features` twice (lines 166/205 and 396/435); the second copies win. Delete the first copies.
- `test_requests_real.py::test_ten_parallel_requests_with_one_key...` fails with `KeyError: 'guest_id'` when Mongo and Kafka are up (also on `main`).
- `property_features` is synthetic and seeded by hand; compute it from bookings and reviews, or run the seed as part of setup.
- Forgot password: deliberately skipped (not in the brief's required features).

### Low
- "1 guests" on cards; amenity labels "Ev charger", "Tv", "Bbq"; same photo on neighbouring cards.
- `/register` silently redirects home; no "Become a host" link on login; no welcome message after sign-up.

## 4. Brief requirements still partly done

From `docs/requirements-traceability.md` (rows marked partly done):

| Req | What is missing |
|---|---|
| R-2.E | Final deck is drafted (6 slides); needs final numbers and rehearsal |
| R-7.16 to R-7.20 | Independent second labeller, then rerun the benchmark table |
| R-7.21 | Approval study has 35 decisions by one reviewer; reject reasons were not saved |
| R-7.22 to R-7.24 | Cases written; judgement and deadlock case were constructed on purpose, say so in the demo |
| R-7.31 | Debate UI browser checks ran with stand-in agents, not the real ones |
| R-7.39 | Reflection measured on/off; result shows no gain, report it honestly |
| R-7.41 | Harness demo pieces exist; rehearse them as one run |
| R-8.4 | AI dashboard: should now show precision/recall after #198; recheck in the browser and on AWS |
| R-9.3 | AI debate timings measured once; repeated runs and WebSocket delivery latency still to do |
| R-9.6 | Failure recovery numbers are existing evidence, not re-measured for the report |
| R-11.1 | Every demo step exists; the full flow has not been rehearsed on the new seed |
| R-13.7 | Five fairness cases exist only as synthetic fixtures; run them on the real agents |
| R-13.12 | Change-impact checklist written; practise one live change (for example pet-friendly filter) |
| R-13.13, R-13.15 | A second team member must re-run each core challenge, not only its owner |
| R-1.4 | No recorded review of assets for branding |
| R-7.7 | Optional Travel Coach not built (optional) |
| Slide 6 | Model routing was not built; the report has a cost estimate only, stated as an assumption |

## 5. Local setup notes (this Mac)
- Mongo runs on port 27018 (27017 is used by another project): `MONGO_PORT=27018 MONGO_URL=mongodb://127.0.0.1:27018 make services-up`.
- Docker Desktop needs Files and Folders (or Full Disk Access) permission for `~/Desktop`, otherwise the init-script mounts fail.
- Demo account passwords from `make seed-demo` are in `~/airbnb-prototype-demo-creds.json`, outside the repo. Never commit them.
- Frontend full-suite runs sometimes time out (also on `main`); booking Kafka e2e tests fail while the full stack is running (also on `main`).
