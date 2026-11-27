# Project Progress Tracker

_Last updated: 2026-11-25 · Nothing below is marked complete without linked evidence._

## Stage status

| Stage | Name | Status | Approved by team? |
|---|---|---|---|
| 1 | Requirements analysis & scope (v3: 13-day plan, demo Wed 2026-11-25) | ✅ Approved 2026-11-12 | Yes |
| 2 | SRS (`docs/requirements.md`, 135 requirements) | ✅ Approved | Yes |
| 3 | User stories, ownership, sprints (`docs/user-stories.md`) | ✅ Approved — **capacity gap still open** (71.0 must-build days vs about 43.5); re-estimate on Day 4 | Yes |
| 4 | UI/UX (`docs/ui-spec.md`) | ✅ Approved; design system built and tested (PR 3) | Yes |
| 5 | Architecture (`docs/architecture.md`, `docs/architecture-decisions.md`) | ✅ Approved | Yes |
| 6 | Database design (`docs/database-design.md`) | ✅ Approved; scripts executed on real MySQL and MongoDB (`docs/evidence/S0/`) | Yes |
| 7 | REST + Kafka contracts (`docs/api-specification.md`, `docs/kafka-event-contracts.md`) | ✅ Approved; topics and envelope verified on a real broker | Yes |
| 8 | Repo & dev environment | 🟨 Mostly done: private repo, CI green on every merge, `main` protected (required approvals still 0), infra, shared libraries, frontend foundation; all four teammates have accepted their invites. Still to do: raise required approvals to 1 | — |
| 9 | Vertical slices | 🟨 In progress: S1 and S5 on `main` with evidence; S2, S3, S12, S15, S16 on `main`, partly open; **S6 to S11 (booking, messaging, reviews) and S13, S14 (AI agents) not started** | — |
| 10 | Redis | ⬜ | — |
| 11 | Kafka + Agentic AI | 🟨 Kafka kit, outbox relay, event logger and `ai-service` (intake, stream, approval, harness) on `main`; the matching, value, risk and fairness agents are not on `main` | — |
| 12 | Docker | ⬜ | — |
| 13 | Testing / CI / perf | 🟨 CI runs lint, the root unit and Kafka tests, the frontend and, from this change, every service's tests against the real stack (before this, `services/*/tests` ran only on developers' machines; a skipped-because-unreachable test now fails the build); search load test, index comparison, Kafka scaling and AI stream benchmarks and a performance report merged (US-38, #53, #57, #58); Redis comparison and booking recovery tests not done | — |
| 14 | Dashboards / demo (AWS = stretch) | 🟨 Platform and AI dashboards merged (#35, #45); guest and host dashboards not started | — |

## Design Pack (Stages 2–7) — submitted for review 2026-11-12

| Document | Verified so far |
|---|---|
| `docs/requirements.md` | Row count by script (135); parent-coverage check pending (Day 3) |
| `docs/user-stories.md` | Estimates summed by script: must-build 71.0 days vs ≈ 43.5 capacity — **gap, see user-stories.md; re-estimate on Day 4** |
| `docs/ui-spec.md` | Reviewed against API routes by hand only |
| `docs/architecture.md`, `docs/architecture-decisions.md` | Diagrams not rendered/checked yet; measured infra memory added (≈ 1.1 GiB for 4 containers) |
| `docs/database-design.md` | **Scripts executed on real MySQL 8.0.46 / MongoDB 7 (2026-11-12):** 21 tables, 16 collections, 11 constraint violations rejected as designed, service-user isolation proven — `docs/evidence/S0/databases-*.txt` |
| `docs/api-specification.md` | All 40 professor endpoints + WS present (checked by script) |
| `docs/kafka-event-contracts.md` | 21 topics + 21 DLQs created on a real broker; envelope + 25 payload schemas validated by 85 unit tests; negative cases proven; smoke test 9/9 — `docs/evidence/S0/smoke-*.json` |

## Vertical slice tracker

| Slice | Owner | Requirement IDs | Status | Depends on | PRs | Commits | Tests | Evidence | Blockers |
|---|---|---|---|---|---|---|---|---|---|
| S0 Walking skeleton | P3 + all | R-1.1, R-6.12–6.14 | ✅ **Verified 2026-11-12.** Local: infra healthy; 105 tests pass (85 event/Kafka unit + 19 REST-kit + 1 real-Kafka); 42 topics; DB constraints proven; smoke 9/9; template service answers over real HTTP. **GitHub:** private repo `akankshashuklaWork/airbnb-prototype`; first CI run on `main` **succeeded, 3/3 jobs** (lint + unit, dependency scan, integration with real MySQL/MongoDB/Redis/Kafka; evidence uploaded as an artifact). **Known follow-ups:** CI actions emit a Node.js 20 deprecation warning (bump action versions later); Starlette test-client `httpx2` warning; teammates not yet added; `main` not yet protected; Mongo `step_log` sink and Dockerfiles (Stage 12) still to do |
| S1 Profiles | P1 | R-4.1, R-4.2, R-5.1.1, R-6.1 | ✅ **On `main` with evidence (built 2026-11-14, landed 2026-11-22).** US-01 guest register, login, get, update, delete, host search; US-02 host register, login, get, update; US-03 frontend API client, auth session and route guards, login and registration forms, live-update toasts, app shell and account page. Verified on real MySQL 8.0: 89 user-service tests (incl. 10 parallel creates of one email → exactly 1 success; 10 parallel host creates → 1 success). US-03: frontend tests, dev-proxy end-to-end run and a real-browser run with screenshots | S0 | #7 to #18 (stacked, merged into branches), landed on `main` by #27 and #28 | see PRs | 89 (`services/user-service/tests/`) + frontend tests | `docs/evidence/S1/` | None known. The earlier `compare_routes` bug was fixed in #6 |
| S2 Listings | P2 | R-4.3, R-5.2.1–2, R-6.2 | 🟨 **US-11 and US-14 on `main` with evidence (landed 2026-11-22).** property-service: host-only create, public get, owner-only update (row lock + `expected_row_version` ⇒ 409 `STALE_VERSION`), soft delete; every change and its `property.updated` outbox row commit in one MySQL transaction. **Verified on real MySQL 8.0.46:** 10-way concurrent edit ⇒ one 200, nine 409; outbox rows = row_version for all 25 test listings. US-14 outbox relay and shared MySQL idempotency helpers in `shared/platform` (#22), relay to real Kafka verified | S0, S1 | #19, #20, #21, #22 | see PRs | 28 unit/contract + 6 MySQL integration tests (author's count) | `docs/evidence/S2/` | Not yet: `instant_book` VERIFIED-host rule; the `shared/platform` change in #22 has not had a P3 review |
| S3 Search | P2 | R-5.1.2, R-9.1, R-9.5, R-13.8 | 🟨 **US-12 on `main` with evidence (landed 2026-11-22).** `POST /properties/search`: city, dates (no booked night in [check_in, check_out)), price range, type, guests, ALL amenities, min rating, own `host_id` (host token; includes DRAFT/INACTIVE); sorts rating_desc/price_asc/price_desc with stable tie-break; paging ≤ 50; `meta.cache` = BYPASS until US-15. Oracle test against MySQL: 21 cases, 0 mismatches. Added 2026-11-24 for the header search (US-42): `POST /properties/facets` (city suggestions, filter bounds, amenity vocabulary), #55. Index comparison: see `docs/evidence/perf/index/` (US-38, #53) | S2 | #26, #23, #55 | see PRs | part 1 contract tests; part 2 oracle on docker compose | `docs/evidence/S3/`, `docs/evidence/perf/` | Not yet: Redis cache (US-15), the cache comparison |
| S4 Redis | P2 | R-13.9 | ⬜ | S3 | — | — | — | — | — |
| S5 Availability | P2 | R-4.7, R-13.3 | ✅ **US-13 on `main` with evidence (landed 2026-11-22).** `POST /properties/availability` QUERY/BLOCK/UNBLOCK (host owner)/RESERVE/RELEASE (service only). Per-property row lock + `calendar_nights` PRIMARY KEY; RESERVE/RELEASE idempotent per reservation_id; `expected_version` ⇒ 409 `STALE_AVAILABILITY`; every change writes `availability.updated` to the outbox. **Verified on real MySQL:** 50-way same-night RESERVE ⇒ 1×200 + 49×409 (6/6 runs); 40 random overlapping requests never hold a night twice | S2 | #24, #25 | see PRs | unit + 7 MySQL race tests; docker compose run 115 passed, 0 skipped (author's file) | `docs/evidence/S5/` | Nothing calls RESERVE or RELEASE yet: the booking-service (P3, S6) does not exist |
| S6 Reservation request | P3 | R-4.4, R-6.3, R-6.10, R-13.4 | 🟨 **US-19 parts 1 and 2a on `main`; part 2b in review: the request now moves end to end.** Part 1: `POST /bookings/request` (202 `PROCESSING`, replay-safe, 503 if the broker is down). Part 2a: the worker's decision (AI approval, property ACTIVE and big enough, duplicate request, dates free, BR-04 price) saved with its history, outbox row and marker in ONE transaction. **Part 2b:** `HttpPropertyDirectory` (down or 5xx ⇒ transient, refusal ⇒ permanent), the consumer process (`python -m app.worker.run`) and the outbox relay process (`python -m app.worker.relay`). **Verified end to end on real property-service, MySQL 8 and Kafka (2026-11-26):** request ⇒ PENDING reservation ⇒ `booking.pending` read back off Kafka; blocked dates ⇒ REJECTED(DATES_UNAVAILABLE) ⇒ `booking.rejected` on Kafka; the same message delivered twice ⇒ one reservation; property-service stopped ⇒ 3 attempts (2 retries) ⇒ record in `booking.requested.dlq`, no reservation saved; after restart, replaying the dead letter ⇒ PENDING (REQ-BOOK-10). **Not done:** instant-book (BR-02), approve/decline/cancel (US-20), WebSocket status, the stop-and-restart recovery proof (US-22), Dockerfiles | S0, S5 | #63, #64, part 2b PR | see PRs | 25 + 4 (part 1), 35 + 7 (part 2a), 18 unit + 4 end-to-end (part 2b) | `docs/evidence/S6/` | Nothing starts the worker or relay automatically yet: run the two commands by hand until Dockerfiles exist |
| S7 Approve/decline/cancel | P3 | R-5.2.4, R-10.2, R-10.6 | ✅ **US-20 done: reads (A), approve and decline (B, B2) on `main`; cancel (C) in review.** `POST /bookings/cancel`: a guest cancels a PENDING request at any time and a CONFIRMED stay until 48 hours before check-in (`422 CANCELLATION_WINDOW_CLOSED`, exactly 48 h still allowed); a host cancels a CONFIRMED stay at any time but must give a reason (`422 REASON_REQUIRED`; the database also refuses 'cancelled by host' without one); a host declines a PENDING request instead of cancelling it. The window is ONE constant (`policy.CANCELLATION_WINDOW_HOURS`), checked by a live-change test (REQ-BOOK-09). Cancelling a CONFIRMED stay commits the cancellation and `booking.cancelled`, then frees the nights in property-service; if that call fails the request answers 503 and repeating the SAME request finishes only the release (the cancellation was remembered in `api_idempotency`, never run twice). Cancelling or declining a PENDING request also frees a hold a failed approve left behind. **Verified on real property-service, MySQL 8 and Kafka (2026-11-27):** cancelling frees the nights in the REAL calendar and another guest can then be approved for them; a cancel landing between RESERVE and the commit leaves nothing held; guest and host (or ten guests) cancelling at once ⇒ exactly one 200, one event, 20 repeats without a failure; raw `booking.cancelled` record read off Kafka. 6 deliberate bugs each make tests fail. **Not done:** instant-book (BR-02), the orphan reaper for holds nobody retries | S6 | #67, #68, #69, part C PR | see PRs | cancel: 32 unit + 8 MySQL + 6 end-to-end; client: 13 new | `docs/evidence/S7/` | `review_prompt` still ignores whether a review exists (US-05); a finished-but-never-retried approve or cancel can leave nights held (over-restrictive, never a double booking) |
| S8 Double-booking | P3 | R-13.1, R-10.5 | ⬜ | S6 | — | — | — | — | — |
| S9 Consumer recovery | P3 | R-13.2, R-9.4, R-9.6, R-10.7 | ⬜ | S6 | — | — | — | — | — |
| S10 Messaging | P1 | R-4.5, R-6.4 | ⬜ | S1 | — | — | — | — | — |
| S11 Reviews | P1 | R-4.6, R-6.5 | ⬜ | S6 | — | — | — | — | — |
| S12 Analytics | P1 (ingest) + all panels | R-6.6, R-8.* | 🟨 **US-07 done (parts 1-3 merged). US-24 parts 1 (event logger, merged) and 2 (platform dashboard) in review.** Part 2: `GET /analytics/platform?minutes=` returns events by topic, per-minute throughput, consumer lag per group and topic, DLQ count, retry count, rejected envelopes and average step latency. Lag and DLQ count are read from Kafka itself; if Kafka cannot be read they are `null` (never a made-up 0). **Verified on real Kafka + Mongo:** lag from the API (4) equals `kafka-consumer-groups --describe`; `dlq_count` (6) equals the sum of the DLQ topics' end offsets from `kafka-get-offsets`. Definitions are in `app/domain/platform.py`. Part 1: every topic and `.dlq` topic stored once in Mongo `event_log` (unique idempotency_key + topic; offset committed only after the row is stored; broken messages kept and flagged). Rows = distinct idempotency keys, so a topic whose key was published more than once has fewer rows than the broker has messages. **US-38 part 1 (AI dashboard) in review:** `GET /analytics/ai?days=` (default 7, 1 to 90, any signed-in role) returns the agent timeline (per agent and message kind: how many, median and slowest seconds after the request), disagreement size (average distinct first choices and score over the DISAGREEMENT challenges), challenge count, votes (KEEP/SWITCH/ABSTAIN), dissent rate (share of finals listing a dissent), approval categories (decisions and rejection reasons) and precision@10 / recall@10 from the newest `eval_runs` row (null when there is none). Labels are agent names, `guest` or `system`, never a guest's id. **Verified:** 8 unit checks, and on real MongoDB the numbers equal an independent Mongo aggregation; a real run (evidence in `docs/evidence/S12/`) matched mongosh on challenges, votes, dissent, decisions and reasons. **Not real yet:** the debates behind it are hand-made (no agents or chair exist), precision/recall are null (no eval runs, US-37), the `eval_runs` field names `precision_at_10` / `recall_at_10` are my assumption. **US-38 load tests and report done (2026-11-25):** `tests/performance/` (search under 1 to 100 users, index comparison, Kafka consumer scaling, AI stream latency) and `docs/performance-report.md`. Measured on one laptop with everything running together, so shapes and comparisons, not capacity. Key findings: search saturates at about 60 to 77 requests per second; the search indexes help one query shape and slow others; three consumers beat one in 4 of 5 rounds but with 4x run-to-run drift; the AI stream's delay (median 270 ms) is the 0.5 s poll. **Not measurable yet:** booking end to end (no booking-service), real agent timing (no agents), the realtime gateway's WebSocket latency (US-23 not built); recovery numbers are existing evidence, not re-measured. **Not done yet for US-24:** a screen for it (frontend, US-51) | all (events) | US-07 and US-24 merged (#31 to #35); US-38 part 1 in review | — | 71 (`services/analytics-service/tests/`, 7 of them need real Kafka or Mongo) | `docs/evidence/S12/us07-ingest-real-kafka-*.txt`, `docs/evidence/S12/us07-part3-trace-real-mongo-*.txt`, `docs/evidence/S12/us24-part1-event-log-real-*.txt`, `docs/evidence/S12/us24-part2-platform-real-*.txt`, `docs/evidence/S12/us38-part1-ai-dashboard-real-*.txt` | — |
| S13 AI parse + match | P4 | R-7.1, R-7.3, R-7.15–7.18 | ⬜ | S2, S5 | — | — | — | — | — (local Qwen decided) |
| S14 Debate | P4 | R-7.2, R-7.4–7.5, R-7.8–7.14, R-13.5, R-13.11 | ⬜ | S13, S11 | — | — | — | — | — |
| S15 Approval + trace UI | P5 | R-7.6, R-7.21, R-7.25–7.31, R-13.6 | 🟨 **US-33 done (4 parts merged); US-36 in review.** `services/ai-service`: `POST /ai/requests`, `GET /ai/tasks/{id}`, the recorder, `GET /ai/results/{id}`, `GET /ai/tasks/{id}/messages` and the WebSocket stream. US-36 adds `POST /ai/tasks/{id}/approve` (as is, or edited with `edited_text` and a `note` as the reason) and `POST /ai/tasks/{id}/reject` (`reason_category` required, `reason` optional): owner only, `Idempotency-Key` required, only while the task is `AWAITING_APPROVAL` (otherwise 409 `INVALID_STATE_TRANSITION`), one decision per task (the first wins; a second one with another key is 409), safe retry (same key and body returns the same answer; after a bus outage the stored decision is published on retry). Publishes `ai.results.approval`; the recorder then moves the task to `COMPLETED` (a moment after the answer, not inside the request). Decisions are stored in Mongo `approvals` (also the data for the 30-recommendation study, REQ-AI-23). **Verified on real Kafka + Mongo with stand-in agents:** approve, edit, reject, repeat, double decision, outage then retry. **US-30 parts 1-2 merged, part 3 (the recommendation card) in review (frontend):** `/assistant` (guests only) is a form where the guest describes the stay; `/assistant/:taskId` follows the stream live and shows what was understood as chips, the six agents with a word for their state, round 1 (each agent's pick, how sure, why), round 2 (the challenges with the answers), round 3 (the votes) and, once the chair has decided, the recommendation: the outcome in words, the recommended property, confidence, reasons, risks, dissent, limits and the agents that did not answer in time, then the generated explanation kept apart from the measured evidence, and what the guest decided. A refresh brings everything back; a dropped connection and a wrong or unknown task have their own messages. No raw code is shown. Checked in real Chrome on desktop and phone against the real stream (evidence in `docs/evidence/S15/`), including a real approve whose decision comes back to the open page. **Not done:** the Approve / Edit / Reject buttons (US-50; until then the card says so and the guest cannot decide from the screen), the polish (US-49), names and photos for properties (shown by id: no endpoint turns an id into a name), a real debate (no agents exist). **US-51 (chart wrappers) is being done by another team member, not by this slice.** **Not done:** REQ-BOOK-11 (the booking side refusing an AI booking without an approval) needs booking-service (US-19); a `NO_MATCH` result cannot be approved or rejected (nothing to decide on); `POST /ai/tasks/{id}/feedback`; no real agents exist yet (US-25 to 28), so this is only checked against hand-made debates; `FAILED`/`TIMED_OUT` task states are not set by anything yet | S14 | feature/s15-ai-intake | — | 57 (`services/ai-service/tests/`; 3 recorder checks run on both memory and real Mongo, 2 request checks on real Kafka+Mongo) | `docs/evidence/S15/us33-part1-intake-real-*.txt`, `docs/evidence/S15/us33-part2-retries-status-real-*.txt`, `docs/evidence/S15/us33-part3-recorder-real-*.txt`, `docs/evidence/S15/us33-part4-stream-real-*.txt`, `docs/evidence/S15/us36-approval-real-*.txt` | — |
| S16 Harness / reflection / improvement | P5 | R-7.32–7.41, R-13.7, R-13.10 | 🟨 **US-34 parts 1-3 merged, part 4 (task timeout and failure) in review** (`services/ai-service/app/harness`). Part 1: `ActionGuard`, `check_output`. Part 2: the plan (7 steps, gating, `changes[]`, `ai_plans`). Part 3: `AgentRunner`/`run_agent` (drops unknown/closed tasks, rejects bad, forbidden or late outputs, fault injection `invalid:<agent>` / `delay:<agent>:<s>`). Part 4: `python -m app.harness.watchdog` closes tasks that cannot finish: `TIMED_OUT` when a task still WAITING/PLANNING/IN_DEBATE is older than `TASK_TIMEOUT_S` (default 60; agents that had not reported are marked `TIMED_OUT` and listed in `missing_agents`), `FAILED` when its plan is `STOPPED` (with the plan's own reason; this wins over a timeout). A task waiting for the guest (`AWAITING_APPROVAL`) is never timed out. The close is a conditional update, so a task that moved on in the meantime is left alone; the recorder cannot move a closed task forward, the agent runner drops later messages for it, and approve/reject answer 409. **Verified:** 17 checks, each on an in-memory store and on real MongoDB; and a real run on Kafka + Mongo (evidence in `docs/evidence/S16/`) where a stuck task was timed out live on its WebSocket, a stopped plan failed its task, a normal task was left alone, a late answer was dropped, and a decision on a closed task was refused. **Still stand-ins:** the agents (US-25 to 28, none exist), the chair (nothing drives the plan or builds a final result), so the full chain in REQ-AI-16/17/18 (a missing agent leads the chair to a `PARTIAL` result) cannot be shown yet. **Not done:** `agent_versions` (promote / rollback), reflection hook, the late flag (late messages are dropped, not stored `late:true`) | S14 | feature/s16-ai-harness | — | 53 (`test_harness.py`) + 11 (`test_plan.py`, 2 on real Mongo) + 19 (`test_runner.py`) + 17 (`test_watchdog.py`, memory and real Mongo) | `docs/evidence/S16/us34-part2-plan-real-mongo-*.txt`, `docs/evidence/S16/us34-part3-runner-real-*.txt`, `docs/evidence/S16/us34-part4-timeout-real-*.txt` | — |

## US-47 host console — implemented, awaiting review

Implemented on `feature/s5-host-console`: host-scoped listing cards, paginated/status-filtered reservations with approve/decline/cancel actions, and a month calendar with drag/click/date-input selection, block/unblock and conflict recovery. Cancellation requires a reason; uncertain action retries retain the request key across navigation and refresh, including cancellation release recovery. In-flight completion refreshes the currently visible property view. Analytics and listing editing remain separate stories. This implementation is ready for peer review; it has not been merged.

Verification entry points: `frontend/src/host/host.test.tsx` and `npm run e2e:host` (see `frontend/README.md` for the real-service setup and test-data effects). Private workflow notes and screenshots are kept outside the repository.

## Story to slice (use the slice number in branch names)

Branch names use the **slice** (S1 to S16 above), not the story number. Derived from the tracker's requirement IDs and owners;
tell the team if a row is wrong.

| Slice | Stories | Example branch |
|---|---|---|
| S0 Walking skeleton | US-09, US-18 | `feature/s0-makefile-setup` |
| S1 Profiles (with the frontend shell) | US-01, US-02, US-03 | `feature/s1-profiles-signup`, `feature/s1-frontend-forms` |
| S2 Listings | US-11, US-14 (outbox) | `feature/s2-listings-create` |
| S3 Search | US-12, US-42 (search bar) | `feature/s3-search` |
| S4 Redis | US-15, US-16 | `feature/s4-redis-cache` |
| S5 Availability | US-13 | `feature/s5-availability` |
| S6 to S9 Booking | US-19, US-20, US-21, US-22 | `feature/s6-reservation-request` |
| S10 Messaging | US-04 | `feature/s10-messaging` |
| S11 Reviews | US-05 | `feature/s11-reviews` |
| S12 Analytics | US-07, US-08, US-24 | `feature/s12-analytics-ingest` |
| S13 to S16 AI | US-25 to US-40 | `feature/s14-debate-chair` |

Stories not listed (for example US-06 saved properties, the frontend polish stories US-41 to US-52) go with the slice of the page
or service they belong to; ask before inventing a new slice number. Existing branches keep their names: they are already merged.

## Owners (draft — swap freely) and extensions

| Role | Person | Slices | Core challenge | Extension to build |
|---|---|---|---|---|
| M1 Identity & Communication | P1 | S1, S10, S11, analytics ingest | — | E1 Waitlist with Auto-Offer |
| M2 Property & Search | P2 | S2, S3, S4, S5 | #4 Redis, 13.3, 13.8 | E3 Live Viewer Presence |
| M3 Booking & Distributed Reliability | P3 | S6, S7, S8, S9, realtime gateway, event-contracts lib | #1 double-booking, #2 consumer recovery, 13.4 | — |
| M4 AI Debate Core | P4 | S13, S14 | #3 three concurrent debates, 13.5, 13.6 | E2 "Why Not This Property?" |
| M5 Harness, Evaluation & Quality | P5 | S15, S16, benchmark, perf (Locust) | #5 agent timeout, 13.7 | — |

Extensions are built Days 9–11 after Tier A is stable; details in `extensions-proposal.md`.

| Extension | Owner | Status | Test | Evidence |
|---|---|---|---|---|
| E1 Waitlist with Auto-Offer | P1 | ⬜ | — | — |
| E2 "Why Not This Property?" | P4 | ⬜ | — | — |
| E3 Live Viewer Presence | P2 | ⬜ | — | — |

## Mandatory core challenges (R-13.14b)

| Core feature | Owner | Strategy ADR | Repro script | Evidence collected | Verified |
|---|---|---|---|---|---|
| #1 Double-booking | P3 | ⬜ | ⬜ | ⬜ | ⬜ |
| #2 Consumer recovery | P3 | ⬜ | ⬜ | ⬜ | ⬜ |
| #3 Three concurrent debates | P4 | ⬜ | ⬜ | ⬜ | ⬜ |
| #4 Redis invalidation | P2 | ⬜ | ⬜ | ⬜ | ⬜ |
| #5 Agent timeout | P5 | ⬜ | ⬜ | ⬜ | ⬜ |

## Team-selected feature status (document completed ones with evidence)

| Feature | Planned? | Done? | Evidence |
|---|---|---|---|
| 13.3 availability conflicts | Yes | ✅ at the availability ledger (50-way race: 1 success, 49 conflicts); not yet through the booking path | `docs/evidence/S5/` |
| 13.4 real-time booking state | Yes | ⬜ | — |
| 13.5 disagreement | Yes | ⬜ | — |
| 13.6 explainable comparison | Yes | ⬜ | — |
| 13.7 fairness tests | Yes | ⬜ | — |
| 13.8 search-strategy experiment | Yes | ⬜ | — |
| Extensions E1 / E2 / E3 | Yes (build, minimum depth) | ⬜ | — |

## Open items
Awaiting team approval of Stage 1 v3 (Python-only backend, Design Pack gating, owner mapping, extensions). Before Day 2: Docker memory → 16 GB, GitHub repo created by P3, Python 3.12 + Ollama on all laptops.

**Key dates:** demo Wed 2026-11-25 · feature freeze Mon 2026-11-23 noon · integration milestone 1 Thu 2026-11-19 · labels complete Thu 2026-11-19.
