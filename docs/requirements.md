# Software Requirements Specification (Design Pack — Stage 2)

**Status:** DRAFT v1 for team review · **Parent trace:** every row cites the professor requirement(s) it implements (`R-…` IDs from [requirements-traceability.md](requirements-traceability.md)).
**Reading guide:** *Priority* A/B/C = effort tier from Stage 1 4 (A = never cut). *Targets* in acceptance criteria (latencies, rates) are **initial targets for a developer laptop**, not results; the performance report states what was actually measured. A requirement is **Done** only when its Test ran and the Evidence is saved under `docs/evidence/<REQ-ID>/`.

**Requirement ID format:** `REQ-<AREA>-<nn>` — GW guest workflows · HW host workflows · USR user service · PROP property service · BOOK booking service · MSG messaging · REV review · ANL analytics · AI agent service · KAF Kafka · DB persistence · CACHE Redis · OBS observability · REL reliability · PERF performance · SEC security · EXT extensions · DEMO · UI user interface (added 2026-11-12 from the team's frontend brief).

---

## 1. Business rules (fixing what the professor left open)

| ID | Rule |
|---|---|
| BR-01 | **Reservation states:** `PENDING, CONFIRMED, DECLINED, REJECTED, CANCELLED, EXPIRED` with the transitions in [database-design.md 4.1](database-design.md). Many overlapping `PENDING` allowed; **at most one `CONFIRMED` per property-night**. |
| BR-02 | **Instant book:** a property flagged `instant_book` skips host approval: the worker goes straight to `CONFIRMED` if `RESERVE` succeeds. Only `VERIFIED` hosts may enable it. |
| BR-03 | **Cancellation:** guest may cancel `PENDING` any time and `CONFIRMED` until **48 h before check-in** (`CANCELLATION_WINDOW_HOURS`, one config constant). Host may cancel `CONFIRMED` any time but **must give a reason**. Cancelling `CONFIRMED` releases the nights. |
| BR-04 | **Price:** `subtotal = nights × nightly_price`; `service_fee = round(0.10 × subtotal, 2)`; `total = subtotal + cleaning_fee + service_fee`; stored in `price_breakdown`. Price is taken from the property at processing time (never from the client). |
| BR-05 | **Stay:** 1–30 nights; `check_in ≥ today`; `guest_count ≤ capacity`; checkout day is not occupied. |
| BR-06 | **Review eligibility:** reservation is `CONFIRMED`, belongs to the guest, `check_out ≤ today`, and has no review yet. Host may respond once. |
| BR-07 | **Host response metrics:** `response_time` = median minutes from a guest's booking request or first message to the host's first reply/decision; `response_rate` = % answered within 24 h. Stored values are seeded; the dashboards compute live values from events. |
| BR-08 | **AI pool:** hard constraints = city, dates available, capacity, `ACTIVE`, and (since 2026-11-30, ADR-009 "Pool constraints") the budget, required amenities and minimum rating the guest states; price and amenity fit remain score inputs among the listings that pass. Pool ≤ 40 properties, frozen as a snapshot per task. |
| BR-09 | **AI actions:** agents may only read pool/features and publish to their own topics. Confirming a booking, changing availability, or sending a message requires a human action (approval row), never an agent. |
| BR-10 | **Approval categories:** `APPROVED_AS_IS`, `EDITED`, `REJECTED` (+ reason category). A booking from an AI task requires `APPROVED_AS_IS`/`EDITED`. |
| BR-11 | **Debate:** timeouts R0 15 s (quorum 2 of 3), R2 10 s, task 60 s; decision rule per ADR-009. |
| BR-12 | **Search default:** only `ACTIVE` properties; sort `rating_desc`, then `nightly_price` asc. |

---

## 2. Guest workflows

| ID | Requirement (the system shall…) | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-GW-01 | let a guest create, update and delete a profile with all 4 Guest attributes | UI form creates a guest (all 11 attributes stored/returned); update persists; delete soft-deletes and subsequent login fails; counters not editable | e2e + API tests | R-5.1.1, R-4.1 | B | M1 |
| REQ-GW-02 | let a guest search by location, dates, price range, property type, capacity, amenities, rating, availability | For each filter and for 10 combined-filter cases, UI results equal the oracle query on seeded data (0 mismatches); empty state shown when none | API test vs oracle SQL; UI e2e | R-5.1.2 | A | M2 |
| REQ-GW-03 | show property details, allow saving, requesting a reservation, and viewing its status | Detail page shows all listing fields + reviews summary; save toggles and count updates ≤ 2 s; request shows `PROCESSING` then live status without refresh | e2e | R-5.1.3 | A | M2/M3 |
| REQ-GW-04 | let guests send/receive messages with hosts | Message sent by guest appears for host (and vice-versa) ≤ 2 s without refresh; order preserved | e2e + API | R-5.1.4 | B | M1 |
| REQ-GW-05 | show booking history, upcoming reservations, cancellations and review prompts | `/bookings/byGuest` pages through all statuses; completed unreviewed stays show a review prompt that opens the review form | API + e2e | R-5.1.5 | B | M3/M1 |
| REQ-GW-06 | show guest analytics (bookings last 30 days, saved-property activity, reservation-status summary, avg match score, recommendation approvals) | Each widget's numbers equal an independent query over the underlying records for a seeded guest (0 discrepancies); changes after a new booking within 5 s | dashboard data test | R-5.1.6, R-8.1 | A | M1 |

## 3. Host workflows

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-HW-01 | let a host create, update, delete listings | All 4 Property attributes stored; update by non-owner → 403; delete hides listing from search | API + e2e | R-5.2.1, R-4.3 | B | M2 |
| REQ-HW-02 | let a host search, filter and edit owned listings | `host_id` filter returns only own listings; edit form round-trips all fields | e2e | R-5.2.2 | B | M2 |
| REQ-HW-03 | let a host manage availability (block/unblock) and view reservation requests | Block shows in calendar; blocked nights can't be booked (409); requests list filtered by status | API + e2e | R-5.2.3, R-4.7 | B | M2/M3 |
| REQ-HW-04 | let a host approve, decline or cancel reservations per BR-01/BR-03 | Approve → `CONFIRMED` + guest notified live ≤ 2 s; decline → `DECLINED`; host cancel without reason → 422; each transition has a history row | API + e2e | R-5.2.4 | A | M3 |
| REQ-HW-05 | let hosts message guests | Same as REQ-GW-04 from host side | e2e | R-5.2.5 | B | M1 |
| REQ-HW-06 | show a host dashboard (funnel, occupancy, avg nightly price, revenue trend, cancellations, rating trend, response time) | Every metric matches an independent query for a seeded host (0 discrepancies); definitions documented | dashboard data test | R-5.2.6, R-8.2 | A | M3 |

## 4. User Service

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-USR-01 | provide `/guests/{create,get,update,delete,search}` and `/hosts/{create,get,update}` exactly as in the API spec | Route-conformance test passes; each endpoint has happy + 401/403/404/422 tests | contract tests | R-6.1 | B | M1 |
| REQ-USR-02 | enforce unique email and reject duplicates | Second create with same email → 409 `DUPLICATE_EMAIL`; concurrent duplicate creates (10 parallel) → exactly 1 success | API + concurrency test | R-6.1, R-3.6 | B | M1 |
| REQ-USR-03 | keep `saved_properties_count` and `booking_count` consistent via events | After N saves/bookings, counters equal N within 5 s; replaying the same event twice does not change the count | integration + duplicate-event test | R-6.15 | B | M1 |
| REQ-USR-04 | provide `POST /auth/login` returning a JWT | Valid credentials → token; wrong → 401; expired → 401 `TOKEN_EXPIRED` | API tests | G4 | B | M1 |

## 5. Property Service

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-PROP-01 | provide `/properties/{create,get,update,delete,search,save,availability}` per spec | Route conformance + per-endpoint tests | contract tests | R-6.2 | A | M2 |
| REQ-PROP-02 | search with all filters, pagination and sort, returning `meta.cache` | Matches oracle; `page_size ≤ 50` enforced; `meta.cache ∈ {HIT,MISS,BYPASS}` | API tests | R-5.1.2 | A | M2 |
| REQ-PROP-03 | maintain the availability ledger with atomic `RESERVE`/`RELEASE`, `BLOCK`/`UNBLOCK`, `QUERY` | Overlapping `RESERVE` → one 200, rest 409; `RESERVE` twice for the same `reservation_id` → idempotent 200; `RELEASE` idempotent | concurrency + unit tests | R-13.1, R-13.3 | A | M2 |
| REQ-PROP-04 | resolve concurrent availability updates deterministically | Two simultaneous `BLOCK`s of overlapping ranges: one wins (201), one 409; disjoint ranges both succeed; `expected_version` mismatch → 409 `STALE_AVAILABILITY` | concurrency test (script) | R-13.3 | C | M2 |
| REQ-PROP-05 | emit `property.updated`/`availability.updated`/`property.saved` through the outbox | Event exists for every committed change; none for rolled-back changes; relay survives restart | integration + restart test | R-6.8 | A | M2 |
| REQ-PROP-06 | update rating/review_count from `review.created` idempotently | After 5 reviews rating equals the mean of the 5 (±0.01); duplicate event changes nothing | integration test | R-4.3 | B | M2 |
| REQ-PROP-07 | validate vocabulary (amenities, types, ranges) | Unknown amenity → 422 with field path | unit tests | R-3.6 | B | M2 |

## 6. Booking Service

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-BOOK-01 | provide `/bookings/{request,get,byProperty,byGuest,approve,decline,cancel}` per spec | Route conformance + endpoint tests | contract tests | R-6.3 | A | M3 |
| REQ-BOOK-02 | accept a booking request asynchronously: validate shape, publish `booking.requested`, return 202 | 202 in ≤ 100 ms p95 (no DB write in API); Kafka down → 503 and no state change | API test + outage test | R-6.10, R-3.5 | A | M3 |
| REQ-BOOK-03 | process requests in a separate worker that validates, prices (BR-04), and writes reservation + history + processed_events + outbox in one transaction | Worker is a separate process; pricing matches BR-04 on 20 cases; failed transaction leaves nothing behind | unit + integration | R-3.5, R-10.6 | A | M3 |
| REQ-BOOK-04 | be idempotent on duplicate requests/events | Same `Idempotency-Key` twice → one reservation, same response; same Kafka message twice → one reservation; different key, same guest/property/overlap → `REJECTED(DUPLICATE_REQUEST)` | duplicate-event + API tests | R-10.2, R-6.15 | A | M3 |
| REQ-BOOK-05 | **never allow two `CONFIRMED` reservations to overlap** (Core #1) | 50 concurrent instant-book requests, same property+dates ⇒ exactly 1 `CONFIRMED`; 10 concurrent approvals of overlapping PENDING ⇒ exactly 1; self-join SQL finds 0 overlaps; passes with 1 and 3 worker instances | `tests/concurrency/` | R-13.1, R-10.5 | A | M3 |
| REQ-BOOK-06 | recover from consumer failure without loss or duplicates (Core #2) | Stop worker after N events published, restart ⇒ all N processed exactly once; offsets, retry logs and `processed_events` captured; before-/after-write crash variants pass | `tests/failure-recovery/` | R-13.2, R-6.11 | A | M3 |
| REQ-BOOK-07 | implement approve/decline/cancel as single transactions with history and outbox | Each transition writes exactly one history row and one outbox event; invalid transition → 409 | API + unit | R-5.2.4, R-10.6 | A | M3 |
| REQ-BOOK-08 | auto-decline overlapping `PENDING` when one is confirmed | After confirm, overlapping PENDING become `DECLINED(DATES_NO_LONGER_AVAILABLE)` with events | integration | R-13.1 | A | M3 |
| REQ-BOOK-09 | enforce cancellation rules (BR-03) from one config module | Guest cancel 47 h before → 422; 49 h → 200; host without reason → 422; changing the constant changes behaviour with no other code edit (live-change drill) | unit tests + drill | R-5.2.4, R-13.12 | A | M3 |
| REQ-BOOK-10 | tolerate property-service outage | With property-service stopped: approve → 503 and state unchanged; worker retries ×3 then DLQ; after restart, replaying the DLQ'd request succeeds | outage test | R-10.7 | A | M3 |
| REQ-BOOK-11 | require a human approval row for AI-originated bookings | Request with `ai_task_id` lacking approval → `REJECTED(INVALID_AI_APPROVAL)`; with approval → proceeds | integration | R-7.36, R-7.29 | A | M3 |
| REQ-BOOK-12 | reconstruct a reservation after restart from history | Script rebuilds status/timeline from `reservation_status_history` equal to the row | integration | R-10.6 | A | M3 |

## 7. Messaging Service

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-MSG-01 | provide `/threads/{open,get,byUser}` and `/messages/{list,send}` per spec | Route conformance + endpoint tests | contract | R-6.4 | B | M1 |
| REQ-MSG-02 | only thread participants may read/send | Non-participant → 403 | API test | R-10.1 | B | M1 |
| REQ-MSG-03 | persist messages with the 4 attributes and delivery status | Fields present; status moves SENT→READ when listed by receiver | API test | R-4.5 | B | M1 |
| REQ-MSG-04 | publish `message.sent` and push it live | Receiver UI shows it ≤ 2 s (p95 measured over 50 messages) | e2e + latency test | R-6.8 | B | M1 |

## 8. Review Service

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-REV-01 | provide `/reviews/{create,get,byProperty,respond}` per spec | Route conformance + tests | contract | R-6.5 | B | M1 |
| REQ-REV-02 | enforce BR-06 (eligibility, one review per reservation, one host response) | Ineligible → 403/422; second review → 409; concurrent duplicate creates (10) → exactly 1 | API + concurrency | R-4.6 | B | M1 |
| REQ-REV-03 | publish `review.created`/`review.responded` and update property rating | Property rating changes ≤ 5 s after create (REQ-PROP-06) | integration | R-6.8 | B | M1/M2 |

## 9. Analytics and Logging Service

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-ANL-01 | provide `/events/ingest` and the five GET analytics endpoints + platform/ai/trace extras | Route conformance + tests | contract | R-6.6 | A | M1 |
| REQ-ANL-02 | `/events/ingest` validates the envelope before publishing; invalid input is counted and never published | 10 malformed envelopes → 10×422, 0 messages on topic, `rejected_envelopes` += 10 | negative test | R-6.13, R-6.17 | A | M1 |
| REQ-ANL-03 | persist every Kafka message (incl. DLQ) to `event_log` once | Duplicate delivery → still 1 row (unique index); count per topic equals broker end offsets within 5 s | integration | R-8.5 | A | M3 |
| REQ-ANL-04 | Guest dashboard (R-8.1 measures) from real data | See REQ-GW-06 | data test | R-8.1 | A | M1 |
| REQ-ANL-05 | Host dashboard (R-8.2 measures) from real data | See REQ-HW-06 | data test | R-8.2 | A | M3 |
| REQ-ANL-06 | Platform dashboard: events by topic, consumer lag, throughput, retry counts, DLQ counts, avg workflow latency, rejected-envelope count | Lag matches `kafka-consumer-groups --describe` ±1 message; DLQ count equals DLQ topic end offsets | data test | R-8.3, R-6.16 | A | M3 |
| REQ-ANL-07 | AI dashboard: publication timeline, disagreement size, challenge count, votes, dissent rate, precision@10, recall@10, approval categories | Numbers equal aggregation over `debate_messages`/`approvals`/`eval_runs` | data test | R-8.4 | A | M5 |
| REQ-ANL-08 | trace view: filter every dashboard/timeline by `trace_id` | One booking trace and one AI trace each show every hop in order with service, latency, status | e2e | R-8.7, R-8.6 | A | M3 |

## 10. AI Agent Service (FastAPI)

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-AI-01 | provide `POST /ai/requests`, `GET /ai/tasks/{id}`, `GET /ai/results/{id}`, `WS /ai/tasks/{id}/stream`, approve/reject (names per API spec) | Route conformance + tests | contract | R-6.7, R-7.25 | A | M5/M4 |
| REQ-AI-02 | **Parser:** NL request → structured requirements (schema-validated) | ≥ 18/20 golden requests parsed to the expected JSON; rules fallback passes ≥ 15/20; LLM failure/timeouts fall back automatically | unit tests (golden file) | R-7.1 | A | M4 |
| REQ-AI-03 | **Matching Agent:** score each pool property vs dates/budget/location/capacity/amenities; ranked list with explained factors | Deterministic: same input ⇒ identical output (10 runs); factors sum to score | unit tests | R-7.3 | A | M4 |
| REQ-AI-04 | **Review and Risk Agent:** detect repeated cancellations, cleanliness complaints, missing amenities, unusual price, unresponsive host | Each signal triggers on a crafted property and not on a clean one; flags in output | unit tests | R-7.4 | A | M4 |
| REQ-AI-05 | ≥ 1 additional independent analysis agent (Value & Convenience) | Produces ranking that differs from matcher on ≥ 30 % of seeded benchmark requests (otherwise retune seeds/weights) | benchmark stat | R-7.8 | A | M4 |
| REQ-AI-06 | **Round 0 isolation:** analysis agents cannot see each other's opinions | Agents' consumer subscriptions exclude `debate.round.0`; test asserts the subscription list and that an agent's output is unaffected by injected peer opinions | unit + integration | R-7.8, R-1.3 | A | M4 |
| REQ-AI-07 | **Chair:** records disagreement (metric per ADR-009), issues specific challenges via `debate.round.1`; auditor **always** challenged | On 50 benchmark requests every task has ≥ 1 auditor challenge; challenges name agent, subject property and evidence refs | integration + stats | R-7.2, R-7.9, R-7.5 | A | M4 |
| REQ-AI-08 | **Round 2:** challenged agents respond; every agent casts KEEP/SWITCH/ABSTAIN with reason referencing stored message ids | 100 % of votes have a reason and ≥ 1 valid `evidence_ref` that exists in `debate_messages` | integration | R-7.10 | A | M4 |
| REQ-AI-09 | **Decision:** consensus or written rule; final contains recommendation, confidence, rationale, risks, dissent, missing agents; disagreement never hidden | Replay script recomputes the decision from stored messages and equals `ai.results.final` on 50/50 tasks | replay test | R-7.11, R-13.5 | A | M4 |
| REQ-AI-10 | **Fairness Auditor** challenges inappropriate signals / ignored good properties | On crafted adversarial pools (REQ-AI-24) it flags the planted bias; outputs objection + evidence | unit + integration | R-7.5, R-13.7 | A | M5 |
| REQ-AI-11 | **Explanation Skill:** plain-language reasons + remaining risks, grounded in evidence | Validator: 0 invented property ids/numbers across 50 explanations; every sentence's facts appear in `evidence_facts` | unit + validator test | R-7.6, R-13.6 | A | M4 |
| REQ-AI-12 | all inter-agent messages travel through Kafka only | Static check (no HTTP client calls between agent modules) + runtime test with network between agent containers blocked still completes a debate | code test + runtime test | R-1.3, R-7.2 | A | M4 |
| REQ-AI-13 | **Persist the complete debate** (tasks, plan, rounds, challenges, votes, status transitions, errors) under one `trace_id` | For a finished task, a query by `trace_id` returns request → plan → R0 ×3 → R1 → R2 → final → explained → approval, in order | integration | R-7.13, R-7.30 | A | M5 |
| REQ-AI-14 | stream live progress over WebSocket with replay | UI shows each agent publish, each challenge, each vote, final verdict as they happen; reconnect replays missed messages; time-to-first-update measured | e2e + latency test | R-7.26, R-7.31 | A | M5 |
| REQ-AI-15 | **Human approval** (approve / edit / reject with reason category) required before action | State `AWAITING_APPROVAL` until a human decides; approval persisted with `trace_id`; no booking possible without it (REQ-BOOK-11) | e2e | R-7.29, R-7.36 | A | M5 |
| REQ-AI-16 | **Harness state/plan:** states per spec; plan with `plan_id↔trace_id`, steps with input/expected output/agent/status; dependency gating; final trace shows plan changes | State history complete for every task; a forced step failure produces retry/skip-with-explanation/safe-stop and a `plan.changes[]` entry | integration | R-7.32, R-7.38 | A | M5 |
| REQ-AI-17 | **Output validation:** invalid agent output rejected | Injected `invalid:matcher` ⇒ message rejected, logged, chair proceeds as missing agent | fault-injection test | R-7.34, R-7.41 | A | M5 |
| REQ-AI-18 | **Timeout & partial results (Core #5):** deadline detection, record missing agent + reason, continue if quorum, final carries limitation/dissent | Injected `delay:risk:30` ⇒ debate completes in ≤ 60 s with `missing_agents=[risk]`, outcome `PARTIAL`, limitation text; latency and quality effect measured vs baseline run | fault-injection test | R-13.10 | A | M5 |
| REQ-AI-19 | **Three concurrent debates, trace isolation (Core #3)** | 3 simultaneous tasks ⇒ per-trace audit: 0 foreign messages, final recommendation ∈ own pool, votes tied to correct `trace_id` | `tests/concurrency/` | R-13.11 | A | M4 |
| REQ-AI-20 | **Reflection:** ≤ 1 cycle; 5 checks; measured effect | Reflection on/off benchmark comparison reported (accuracy, latency, approval rate); notes stored | benchmark | R-7.39 | C | M5 |
| REQ-AI-21 | **Self-improvement:** feedback stored; versioned change; evaluate vs previous + baseline; manual promotion; rollback | One accepted version with before/after metrics; one rejected-as-unreliable example; rollback restores prior version and results | eval script | R-7.40 | C | M5 |
| REQ-AI-22 | **Benchmark:** 50 requests, ≥ 4 categories, pool ≥ 200, two independent labelers before running, adjudication, human ceiling; metrics P@10, R@10, mean rank for 5 configurations | Files present with timestamps showing labels precede the first full run; table values generated by a script from raw outputs | eval pipeline | R-7.15–7.20 | A | M5 |
| REQ-AI-23 | **Human-in-the-loop study:** ≥ 30 recommendations categorised approved/edited/rejected with reasons | 30+ approval records by real people | study log | R-7.21 | A | M5 |
| REQ-AI-24 | **Fairness tests:** adversarial cases (expensive, popular area, highly reviewed host, property type, host with more history) with verdict acceptable/unfair/inconclusive; rule changed if unfair; original → objection → revised result | ≥ 3 cases documented with data | fairness test suite | R-13.7 | C | M5 |
| REQ-AI-25 | **Explainable comparison:** compare recommended vs ≥ 1 rejected alternative; change one weight and rerun to show ranking change; separate evidence from generated text | Before/after ranking table produced by script | script | R-13.6 | C | M4 |
| REQ-AI-26 | **Qualitative analysis:** 3 wrong cases, 3 auditor-changed cases, 1 deadlock case | Each traced through round messages | report | R-7.22–7.24 | A | M4/M5 |

## 11. Kafka infrastructure

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-KAF-01 | topics per the registry (21 + DLQs), created by script, auto-create off | `kafka-topics --list` equals `topics.yaml` | smoke test | R-6.8 | A | M3 |
| REQ-KAF-02 | every message uses the shared envelope; producers validate before publish | Unit tests: 7 required fields, no extras, UTC `Z`, `event_type` ↔ topic rule, payload schema | unit tests | R-6.12–6.13 | A | M3 |
| REQ-KAF-03 | consumers validate after consuming; invalid ⇒ DLQ with original `trace_id` + reason; counted | 9 negative cases from Kafka contracts 10 each produce a DLQ record or logged skip | negative tests | R-6.14, R-6.17 | A | M3 |
| REQ-KAF-04 | consumer groups scale: 1 vs N instances share partitions | With 3 booking-worker instances all 3 partitions assigned; throughput comparison recorded | scaling test | R-6.9, R-9.4 | A | M3 |
| REQ-KAF-05 | at-least-once safe via idempotency (see ADR-004) | Duplicate-event test passes for every consumer group that writes state | duplicate tests | R-6.15 | A | all |
| REQ-KAF-06 | bounded retries with backoff, then DLQ | Poison message ⇒ exactly 3 attempts logged with 0.5/1/2 s (±20 %) spacing, then 1 DLQ record; others unaffected | retry test | R-10.3, R-10.4 | A | M3 |
| REQ-KAF-07 | `trace_id` unchanged end-to-end | For a booking and an AI task, all events/logs share one `trace_id` (query returns 100 % consistency) | trace test | R-6.12 | A | all |
| REQ-KAF-08 | ≥ 1 end-to-end async workflow UI→Kafka→DB→UI | Booking flow (4 of architecture) works from the UI with live status | e2e | R-6.10 | A | M3 |
| REQ-KAF-09 | offset/lag monitoring | Lag per group visible on Platform dashboard and Kafka UI | data test | R-8.3 | A | M3 |
| REQ-KAF-10 | outbox relay publishes every committed event at least once, in order per aggregate | Kill relay mid-run ⇒ after restart no committed event missing | integration | R-13.2 | A | M2/M3 |

## 12. Database persistence

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-DB-01 | creation scripts build all MySQL tables and Mongo collections/indexes from scratch | Fresh containers ⇒ scripts run with exit 0; `SHOW CREATE TABLE`/`getIndexes` saved as evidence | smoke test | R-3.7 | A | M1 |
| REQ-DB-02 | constraints/indexes per design (PK, FK, UNIQUE, CHECK) | Negative inserts (bad dates, negative price, duplicate night) are rejected by the DB itself | constraint tests | R-3.6 | A | owners |
| REQ-DB-03 | schema diagram, sample rows/documents, justification | Files exist and match the live schema | review | R-3.3, R-3.10 | A | M1 |
| REQ-DB-04 | ≥ 200 properties + hosts + guests + reservations + reviews seeded deterministically | Seed script with fixed random seed; counts asserted; includes tension cases | seed test | R-7.15 | A | M2/M5 |
| REQ-DB-05 | each service has model + data-access layer separated from handlers | Code review checklist; handlers never contain SQL | review | R-3.4 | A | all |
| REQ-DB-06 | MongoDB schema validation on reviews/messages | Invalid document insert rejected | unit | R-3.9 | B | M1 |

## 13. Redis caching (Core #4)

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-CACHE-01 | cache search results (cache-aside, TTL 60 s) | First call `MISS`, identical second call `HIT`; shown in response `meta` and `X-Cache` | integration | R-13.9 | A | M2 |
| REQ-CACHE-02 | invalidate on price/availability/listing change | After host price update, next identical search returns `MISS` with the **new** price; 100 concurrent update/read races ⇒ 0 stale reads after the update returned | race test | R-13.9 | A | M2 |
| REQ-CACHE-03 | stay correct when Redis is unavailable | Redis stopped ⇒ searches return 200 (`BYPASS`), 0 errors, latency increase recorded; restart ⇒ caching resumes | outage test | R-13.9 | A | M2 |
| REQ-CACHE-04 | measure latency improvement, throughput, hit ratio, invalidation cost, error rate | JMeter runs (same dataset & workload) for cached vs uncached; raw CSV + graphs | perf test | R-13.9, R-9.1 | A | M2 |
| REQ-CACHE-05 | compare ≥ 2 search strategies on one dataset/workload | MySQL-indexed vs MySQL-no-index vs cached (± FULLTEXT) with latency, throughput, memory/CPU, errors; written recommendation by query pattern | perf test | R-13.8, R-9.5 | C | M2 |

## 14. Observability · Reliability · Performance · Security

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-OBS-01 | every important workflow step writes `trace_id, event_type, service, timestamp, latency, status, error` | 100 % of steps in a sample booking and AI trace have all 7 fields | trace test | R-8.6 | A | all |
| REQ-OBS-02 | structured logs carry `trace_id` | grep by `trace_id` across container logs reconstructs the journey | manual + script | R-8.7 | A | all |
| REQ-OBS-03 | dashboards use real data only (no hard-coded series) | Running a scripted workload changes the charts accordingly; code search finds no static data arrays | review + demo | R-8.5 | A | panel owners |
| REQ-REL-01 | meaningful HTTP codes and error bodies | Every row of API 1.1 exercised by a test | contract tests | R-10.1 | A | all |
| REQ-REL-02 | idempotency keys on booking request, approval actions, consumers | See REQ-BOOK-04, REQ-KAF-05 | tests | R-10.2 | A | M3 |
| REQ-REL-03 | the five reliability tests exist and run from one command each: service outage, consumer restart, duplicate event, malformed event, unavailable-date conflict | `make test-reliability` produces all five evidence files | scripts | R-10.7 | A | M3 |
| REQ-REL-04 | health/ready endpoints; compose health checks | `docker compose ps` shows all healthy; stopping MySQL turns `/ready` of dependents to 503 | smoke | R-3.2 | A | all |
| REQ-PERF-01 | property search: throughput, avg, p50, p95, p99, error rate under increasing concurrency (e.g. 1,5,10,25,50,100 users) | CSV + graph; workload/duration/dataset/machine stated | JMeter | R-9.1 | A | M2/M5 |
| REQ-PERF-02 | booking request end-to-end time API→Kafka→worker→DB | Distribution over ≥ 200 requests (p50/p95/p99) | script | R-9.2 | A | M3 |
| REQ-PERF-03 | AI debate: time to first agent update, challenge, verdict, WS latency | ≥ 10 debates measured | script | R-9.3 | A | M5 |
| REQ-PERF-04 | Kafka scaling: 1 vs 3 consumers, and group comparison | Throughput table + lag graph | script | R-9.4 | A | M3 |
| REQ-PERF-05 | index impact: search with vs without selected indexes | `EXPLAIN ANALYZE` + latency table | script | R-9.5 | A | M2 |
| REQ-PERF-06 | failure-recovery metrics: retry duration, duplicate prevention, DLQ count, consistency after restart | Table with raw numbers | script | R-9.6 | A | M3 |
| REQ-PERF-07 | WebSocket notification latency (event → UI) | p50/p95 over ≥ 100 events | script | R-13.4 | C | M3 |
| REQ-PERF-08 | report: graphs, configuration comparison, bottleneck analysis, demo configuration and why | `docs/performance-report.md` with reproducible commands | review | R-9.7 | A | M5 |
| REQ-SEC-01 | JWT auth on all non-public endpoints; role + ownership checks | Matrix test: each endpoint × {no token, wrong role, non-owner, owner} | contract tests | R-10.1, G4 | A | all |
| REQ-SEC-02 | no secrets in git; `.env.example` only | Secret scan in CI/pre-commit passes | CI check | — | B | M1 |
| REQ-SEC-03 | reject unknown fields / oversize input | `extra="forbid"`; body size limit | unit | R-3.2 | B | all |

## 15. Extensions, real-time, demo

| ID | Requirement | Acceptance criteria | Test | Parent | Pri | Owner |
|---|---|---|---|---|---|---|
| REQ-RT-01 | collaborative booking state: viewers of a property see date unavailability live; stale booking prevented | Guest A's open page updates without refresh ≤ 2 s after Guest B's booking; A's submit for those dates → `REJECTED` | two-browser e2e | R-13.4 | C | M3 |
| REQ-EXT-01 | **E1 Waitlist with Auto-Offer** | Cancel → first waiter offered live; offer expiry → next in line; duplicate cancel event ⇒ one offer; concurrent new booking can't steal the held slot | integration + script | R-13.14a | C | M1 |
| REQ-EXT-02 | **E2 "Why not this property?"** | For 10 runner-ups the factor deltas equal recomputed scores; flipping change really flips the ranking when applied | script | R-13.14a | C | M4 |
| REQ-EXT-03 | **E3 Live viewer presence** | Count tracks 2 browsers; drops ≤ 45 s after one closes; Redis down ⇒ page works without badge | e2e | R-13.14a | C | M2 |
| REQ-EXT-04 | extension proposals documented (purpose, benefit, tech, challenges, feasibility) | `docs/extensions-proposal.md` edited by the team | review | R-13.14a | A | all |
| REQ-DEMO-01 | demonstrate the 18-point final demo list incl. one failure and one concurrent case live | `docs/demo-checklist.md` ticked after full dry run Day 13 | rehearsal | R-11.1, R-13.13 | A | all |
| REQ-DEMO-02 | live-change readiness: impact checklist (service, API, event, schema, cache, tests, dashboard) + 3 rehearsed drills (pet-friendly filter, cancellation window, min host rating) | Each drill completed ≤ 10 min in rehearsal | rehearsal | R-13.12 | A | all |
| REQ-DEMO-03 | evidence pack: reproducible command per concurrency/failure/cache/benchmark test; raw Kafka records, offsets, queries, logs, trace IDs | `docs/evidence/` index with commands + outputs | review | R-13.13 | A | all |
| REQ-UI-01 | provide a small reusable design system (tokens + ≥ 20 accessible components, incl. buttons, inputs, chips, cards, modals, drawers, tabs, status pills, toasts, skeletons, empty/error states) with no page-specific duplicate styling | `/design` showcase renders every component in default/hover/focus/disabled/error states; tokens defined once in the Tailwind config | component tests + review | team brief 14 | A | M1 |
| REQ-UI-02 | provide a sticky header with brand, segmented search (Where · Check-in · Check-out · Guests · Search), role-aware navigation and account menu; compact search on small screens | Segmented bar fully keyboard-operable; at 375 px it collapses to a compact control opening a full-screen sheet | Playwright (desktop + mobile) | team brief 1 | B | M1 |
| REQ-UI-03 | Home/search page with category chips, responsive card grid (1/2/3/4 columns), cards (large image, save heart, location, rating, short category/description, price/night, availability info) and a filter drawer covering all required filters | All 8 5.1 filters reachable in the drawer; skeleton, empty and error states present; card hover/focus states | Playwright + visual check at 375/768/1280 | team brief 2–4, R-5.1.2 | A (functional) / C (polish) | M2 |
| REQ-UI-04 | Property detail page: title row, image gallery with lightbox, overview/host/amenities/description/reviews, sticky booking card (bottom bar on mobile) | Booking card keeps price, dates, guests, availability state, request button and price breakdown visible while scrolling | Playwright | team brief 5 | B / C | M2 |
| REQ-UI-05 | Multi-step booking experience with price breakdown (incl. cleaning fee and total) and polished status components for Requested, Approved, Declined, Cancelled, Unavailable | No raw database enum is ever shown to the user (test greps rendered text); status transitions animate in place | Playwright + text assertion | team brief 6 | A / C | M3 |
| REQ-UI-06 | Dashboards (guest, host, platform, AI) share one lightweight visual style and provide a table alternative for charts | All required measures from R-8.1–8.4 present; every chart has an accessible text/table equivalent | e2e + axe | team brief 7–8, 13 | B | M5 |
| REQ-UI-07 | Messaging UI as a two-pane inbox with property context, timestamps, delivery states; separate list/conversation views on mobile | Verified at 375 px and 1280 px | Playwright | team brief 9 | B / C | M1 |
| REQ-UI-08 | AI experience: parsed-requirement chips; live debate with per-agent state (Waiting/Processing/Completed/Timed out/Failed), Rounds 0/1/2/Final, each agent's recommendation + confidence + reasons, disagreements, challenges, votes, abstentions, dissent; final recommendation card (image, match score, reasons, risks, agreement/disagreement, fairness-audit result, confidence, alternative comparison); Approve/Edit/Reject with reason; **measured evidence visually separated from generated explanation** | Every element above rendered from a real stored/streamed debate (no placeholders); reason required for Reject, optional for Edit | Playwright on a real run | team brief 10–11, R-7.31, R-13.6 | A / B | M4/M5 |
| REQ-UI-09 | Responsive for desktop, tablet and mobile (guest experience mobile-first) | No horizontal scroll and no overlapping controls at 375, 768, 1280 px on every hero page; touch targets ≥ 44 px | Playwright screenshots + checks | team brief 15 | B | all |
| REQ-UI-10 | Accessibility: semantic HTML, keyboard navigation, visible focus, labels, contrast (≥ 4.5:1 text, ≥ 3:1 UI), accessible modals and form validation | `@axe-core/playwright` reports 0 serious/critical violations on every hero page; keyboard-only run completes search → detail → booking request | axe + keyboard e2e | team brief 16 | A | M1 / all |
| REQ-UI-11 | Originality: Airbnb-inspired, not copied — the project name "Airbnb Prototype" appears as plain text only; own icon, Lucide icons, own copy and generated imagery; unaffiliated disclaimer on every page | Frontend source scan finds no Airbnb logo/wordmark image, typeface, brand-colour constant or copied asset; the project name is defined once (`brand.ts`); disclaimer present in the page footer; no downloaded listing photos | review + `grep` check | team brief 17 | A | all |
| REQ-UI-12 | Real-time updates without refresh for: reservation status, host approve/decline, availability change, overlapping booking by another guest, agent publication, chair challenge, votes, final recommendation | Two-browser-context Playwright test sees each update ≤ 2 s without reload; transitions are subtle (no blocking alerts) | Playwright (two contexts) | team brief 12, R-13.4, R-6.10 | A | M3 / M4 |

---

## 16. Counts and coverage

**135 requirements** (UI 12 · GW 6 · HW 6 · USR 4 · PROP 7 · BOOK 12 · MSG 4 · REV 3 · ANL 8 · AI 26 · KAF 10 · DB 6 · CACHE 5 · OBS 3 · REL 4 · PERF 8 · SEC 3 · RT 1 · EXT 4 · DEMO 3 — counted by script). Each row cites a parent `R-*` ID or an explicit "ours" reason (`G4`, `—`). **Not yet checked:** that *every* M-class RTM row has at least one child here. Action (Day 3): a small script cross-references `R-*` IDs in the RTM against the Parent column of this file and lists any M-class row with no child; the RTM gets a `REQ-*` column afterwards.
