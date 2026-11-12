# User Stories, Ownership and Sprint Plan (Design Pack — Stage 3)

**Status:** DRAFT v1 · Estimates are **person-days of focused work including tests and evidence** (optimistic, AI-assisted, with understanding checkpoints). They get **re-calibrated on Day 4** from real velocity. Owners: M1 Pragnaya · M2 Kshitija · M3 Akanksha · M4 Pagya · M5 Apporva (draft — swap by interest).

**Definition of Done (every story):** code + unit tests · integration test against real containers · acceptance criteria in the linked `REQ-*` verified · evidence file saved in `docs/evidence/<story>/` · PR from a feature branch reviewed by one other person · docs updated (API/Kafka/DB if touched) · owner can answer the story's "defend it" card.

---

## 1. Story catalogue

Format: **As a** role **I want** goal **so that** objective. Priority A/B/C = Stage 1 tiers. "Topics" = Kafka topics touched. "DB" = stores touched.

### M1 — Identity, Communication, Analytics, Frontend shell (Pragnaya)

| ID | Story | Pri | Days | REQ (acceptance) | Depends | Services · Topics · DB | Tests |
|---|---|---|---|---|---|---|---|
| US-01 | As a **guest** I want to register, log in and manage my profile so that I can use the platform | B | 1.5 | GW-01, USR-01/02/04 | S0 | user-service · — · MySQL user_db | API contract; duplicate-email concurrency; login/JWT; UI e2e |
| US-02 | As a **host** I want to register and manage my host profile so that I can list properties | B | 0.5 | USR-01 | S0 | user-service · — · user_db | API contract |
| US-03 | As **any user** I want a navigable web app with login and live updates so that journeys work end to end | A | 1.0 | GW-*, HW-* (shell) | US-01 | frontend · — · — | Component smoke tests; auth guard |
| US-04 | As a **guest/host** I want to message the other party so that we can coordinate a stay | B | 1.5 | GW-04, HW-05, MSG-01..04 | US-01, US-23 | messaging-service · `message.sent` · Mongo | Contract; participant auth; live latency |
| US-05 | As a **guest** I want to review a completed stay, and as a **host** reply, so that others can trust ratings | B | 1.5 | REV-01..03, GW-05 | US-01, US-20 | review-service · `review.created/responded`, consumes `booking.*` · Mongo | Contract; eligibility; duplicate-create concurrency |
| US-06 | As a **guest** I want to see my saved properties and have counts stay correct so that I can shortlist | B | 1.0 | USR-03 | US-12, US-14 | user-worker · `property.saved` · user_db | Duplicate-event test; UI e2e |
| US-07 | As the **platform** I want ingestion, event log and a trace view so that every journey is observable | A | 1.5 | ANL-01/02/08, OBS-01 | US-18 | analytics-service · `property.viewed` · Mongo | Malformed-envelope negative test; trace consistency |
| US-08 | As a **guest/host** I want dashboards on real data so that I can see my activity | A | 2.0 | GW-06, HW-06, ANL-04/05 | US-07, US-20 | analytics-service · consumes `booking.*` · Mongo | Data tests vs independent queries |
| US-09 | As the **team** I want a one-command environment (compose, DB init, CI) so that everyone runs the same system | A | 1.5 | DB-01, REL-04, SEC-02 | — | infra · — · all | Fresh-clone smoke test |
| US-10 | **E1** As a **guest** I want a waitlist with automatic offers so that I can get cancelled dates | C | 2.0 | EXT-01 | US-20, US-23 | booking-service(waitlist), waitlist-worker · `waitlist.*`, `booking.cancelled` · booking_db | Integration; duplicate cancel; concurrent steal |

### M2 — Property, Search, Availability, Redis (Kshitija)

| ID | Story | Pri | Days | REQ | Depends | Services · Topics · DB | Tests |
|---|---|---|---|---|---|---|---|
| US-11 | As a **host** I want to create/edit/delete listings so that guests can find them | B | 1.5 | HW-01/02, PROP-01/07 | US-02 | property-service · — · property_db | Contract; ownership 403 |
| US-12 | As a **guest** I want to search and filter so that I find suitable stays | A | 2.0 | GW-02, PROP-02, GW-03 | US-11, seed | property-service · — · property_db | Oracle comparison on seed; UI e2e |
| US-13 | As a **host** I want to block/unblock dates and as the **system** reserve nights atomically so that nobody is double-booked | A | 2.5 | HW-03, PROP-03/04 | US-11 | property-service · `availability.updated` · property_db | Concurrency (`RESERVE`); version conflict |
| US-14 | As the **platform** I want a transactional outbox and shared idempotency helpers so that events are never lost | A | 1.5 | PROP-05, KAF-10 | US-18 | property-worker · all outbox topics · property_db | Relay restart; rollback ⇒ no event |
| US-15 | As a **guest** I want fast, fresh search results (Redis) so that browsing is responsive and never stale | A | 2.0 | CACHE-01..03 | US-12, US-14 | property-service · `property.updated` · Redis | Hit/miss; race; Redis-down |
| US-16 | As the **team** I want measured evidence for cache, indexes and search strategies | A | 1.5 | CACHE-04/05, PERF-01/05 | US-15 | tests/performance · — · MySQL/Redis | Locust CSV + graphs |
| US-17 | **E3** As a **guest** I want to see how many people are viewing a listing so that I understand demand | C | 1.0 | EXT-03 | US-23 | realtime/property · — · Redis | Two-browser e2e; Redis-down |

### M3 — Booking, Reliability, Real-time, Platform (Akanksha)

| ID | Story | Pri | Days | REQ | Depends | Services · Topics · DB | Tests |
|---|---|---|---|---|---|---|---|
| US-18 | As **every service** I want one envelope validator, Kafka wrapper, retry and DLQ library so that messaging is uniform | A | 2.0 | KAF-01/02/03/06/07 | — | shared/platform · all topics · — | Unit; negative cases; poison message |
| US-19 | As a **guest** I want to request a reservation and see its status so that I can plan | A | 2.5 | BOOK-01..04, GW-03, KAF-08 | US-18, US-13 | booking-service + booking-worker · `booking.requested/pending/rejected` · booking_db | Duplicate request/event; pricing; e2e |
| US-20 | As a **host** I want to approve, decline or cancel reservations so that I control my calendar | A | 2.0 | BOOK-07/08/09, HW-04 | US-19 | booking-service · `booking.approved/declined/cancelled` · booking_db | State machine; rule drill; UI e2e |
| US-21 | As the **platform** I want proof that double-booking is impossible | A | 1.5 | BOOK-05 | US-19, US-20 | tests/concurrency · — · booking_db, property_db | 50-way race; 10 approvals; SQL overlap check |
| US-22 | As the **platform** I want proof of recovery after consumer/service failure | A | 2.0 | BOOK-06/10/12, KAF-04/05, REL-03 | US-19 | tests/failure-recovery · DLQ topics · booking_db | Stop/restart; before/after-write crash; outage |
| US-23 | As a **guest** I want live status and live availability without refresh | A | 1.5 | RT-01, MSG-04 (push), GW-03 | US-19 | realtime-gateway · `booking.*`, `availability.updated` · Redis | Two-browser e2e; latency |
| US-24 | As the **platform** I want every event recorded and a platform dashboard (lag, DLQ, throughput) | A | 1.5 | ANL-03/06, KAF-09 | US-18 | analytics-logger · all + DLQ · Mongo | Counts equal broker offsets |

### M4 — AI debate core (Pagya)

| ID | Story | Pri | Days | REQ | Depends | Services · Topics · DB | Tests |
|---|---|---|---|---|---|---|---|
| US-25 | As a **guest** I want my natural-language request turned into structured search requirements and a candidate pool | A | 2.0 | AI-02 | seed, US-12 | agent-parser · `ai.requests` · Mongo `property_pools` | 20 golden requests (LLM + rules) |
| US-26 | As the **system** I want independent Matching and Value analyses | A | 1.5 | AI-03/05/06 | US-25 | agent-matcher/value · `debate.round.0` · — | Deterministic; isolation |
| US-27 | As the **system** I want a Risk analysis from review/host signals | A | 1.5 | AI-04 | US-25 | agent-risk · `debate.round.0` · Mongo `property_features` | Per-signal unit tests |
| US-28 | As the **chair** I want to plan, collect opinions with deadlines, measure disagreement, challenge, count votes, and decide with a written rule | A | 3.0 | AI-07/08/09, AI-26 | US-26, US-27, US-34 | agent-chair · `debate.round.1`, `ai.results` · Mongo | Table-driven rule tests; replay |
| US-29 | As a **guest** I want a plain-language explanation grounded in evidence | A | 1.0 | AI-11 | US-28 | agent-explainer · `ai.results` · — | Validator test (no invented facts) |
| US-30 | As a **guest** I want to watch the debate live (opinions, challenges, votes, verdict) | A | 1.5 | AI-14 (UI half) | US-33 | frontend · WS · — | UI e2e on real run |
| US-31 | As the **platform** I want proof of three isolated concurrent debates and replayable decisions | A | 1.0 | AI-19, AI-09 | US-28 | tests/concurrency · AI topics · Mongo | 3 parallel; contamination negative test |
| US-32 | **E2** As a **guest** I want to know why a property wasn't recommended | C | 1.0 | EXT-02 | US-28 | ai-api · — · Mongo | Flip-confirmation script |

### M5 — AI harness, evaluation, platform quality (Apporva)

| ID | Story | Pri | Days | REQ | Depends | Services · Topics · DB | Tests |
|---|---|---|---|---|---|---|---|
| US-33 | As a **guest** I want to submit a request, track status and stream progress | A | 2.5 | AI-01/13/14 | US-18 | ai-api + ai-recorder · AI topics · Mongo | Contract; WS replay; latency |
| US-34 | As the **platform** I want a harness (state, plan, validation, deadlines, ActionGuard) around every agent | A | 3.0 | AI-12/16/17, KAF-05 | US-18 | ai-service/harness · AI topics · Mongo | Invalid output; forbidden action; plan gating |
| US-35 | As the **system** I want a Fairness and Bias Auditor that always challenges | A | 1.5 | AI-10 | US-34, US-26 | agent-auditor · `debate.round.2` · — | Planted-bias cases |
| US-36 | As a **guest** I want to approve, edit or reject a recommendation with a reason | A | 1.0 | AI-15, AI-23, BOOK-11 | US-33 | ai-api, booking-worker · `ai.results.approval` · Mongo, booking_db | e2e; booking-without-approval blocked |
| US-37 | As the **team** I want a 200-property pool, 50 requests, labels and an evaluation runner | A | 3.0 | AI-22, DB-04 | US-12 | evaluation · — · Mongo | Labels precede runs; script-generated table |
| US-38 | As the **team** I want the AI dashboard, load tests and performance report | A | 2.0 | ANL-07, PERF-01..08 | US-24, US-33 | analytics/tests · — · Mongo | Numbers equal raw aggregation |
| US-39 | As the **platform** I want timeout and invalid-output behavior proven | A | 1.0 | AI-18 | US-28, US-34 | tests/failure-recovery · AI topics | `delay:risk:30`, `invalid:matcher` |
| US-40 | **Extras:** reflection, self-improvement, fairness tests, explainable comparison | C | 2.5 | AI-20/21/24/25 | US-37 | harness/evaluation · — · Mongo | Before/after metrics; rollback |

---

### 1.1 UI design-system and polish stories (added 2026-11-12 from the team's frontend brief)

Owner is explicit in this table. Priority **B/C here means: functional version first (already inside the earlier stories), polish only after Core challenges have evidence** (ui-spec §13 polish ladder).

| ID | Story | Pri | Days | REQ | Depends | Owner | Tests |
|---|---|---|---|---|---|---|---|
| US-41 | As the **team** I want a design system (tokens, ~25 accessible components, `/design` showcase) so that every page is consistent and fast to build | A | 2.5 | UI-01, UI-10 | US-09 | M1 | Component tests; axe on `/design` |
| US-42 | As a **guest** I want a sticky header with a segmented search (Where/Check-in/Check-out/Guests), compact mobile search, account menu and bottom tab bar | B | 1.5 | UI-02 | US-41 | M1 | Playwright desktop + mobile; keyboard |
| US-43 | As a **guest** I want Home/search polish: category chips, filter drawer (price slider, date picker, guest stepper, amenities), card skeleton/empty/error | C | 1.5 | UI-03 | US-12, US-41 | M2 | Playwright; 3 breakpoints |
| US-44 | As a **guest** I want a property detail page with gallery mosaic + lightbox and a sticky booking card (mobile bottom bar) | C | 1.5 | UI-04 | US-12, US-41 | M2 | Playwright; axe |
| US-45 | As a **guest** I want a multi-step booking flow with price breakdown and polished status pills | C | 1.0 | UI-05 | US-19, US-41 | M3 | Playwright; no raw enums rendered |
| US-46 | As a **guest** I want a dashboard with upcoming, history, saved, messages, reviews and recommendation activity sections | C | 1.0 | UI-06 | US-08, US-41 | M1 | e2e |
| US-47 | As a **host** I want listing cards, a reservation list and a month calendar with drag-to-block | C | 1.5 | UI-06, HW-03 | US-13, US-20, US-41 | M2 | e2e; conflict toast |
| US-48 | As a **guest/host** I want a two-pane inbox (separate views on mobile) with delivery states | C | 0.5 | UI-07 | US-04, US-41 | M1 | Playwright mobile |
| US-49 | As a **guest** I want to watch agent status rows, rounds, opinions, challenges, votes and dissent live | B | 1.5 | UI-08, AI-14 | US-30, US-41 | M4 | Playwright on a real run |
| US-50 | As a **guest** I want a premium recommendation card (score, comparison, fairness result, evidence vs explanation) with Approve/Edit/Reject + reason | B | 1.5 | UI-08 | US-36, US-41 | M5 | Playwright; reason required on reject |
| US-51 | As the **team** I want chart wrappers giving all four dashboards one light visual style with table alternatives | B | 1.0 | UI-06 | US-41 | M5 | axe; table toggle test |
| US-52 | As the **team** I want an accessibility + responsive pass (axe, keyboard-only flow, 375/768/1280) on every hero page | B | 1.5 | UI-09, UI-10, UI-12 | US-42–50 | M1 | axe 0 serious/critical |

## 2. Effort versus capacity (computed by script from the tables above, not guessed)

| Owner | Tier A | Tier B | **A + B (must build)** | Tier C (polish / extras / extensions) |
|---|---|---|---|---|
| M1 Pragnaya | 8.5 | 9.0 | **17.5** | 3.5 |
| M2 Kshitija | 9.5 | 1.5 | **11.0** | 5.5 |
| M3 Akanksha | 13.0 | 0.0 | **13.0** | 1.0 |
| M4 Pagya | 11.5 | 1.5 | **13.0** | 1.0 |
| M5 Apporva | 14.0 | 2.5 | **16.5** | 2.5 |
| **Team** | 56.5 | 14.5 | **71.0** | 13.5 |

**Balance problem:** M1 (Pragnaya) carries 17.5 must-build days versus 11.0 for M2 — the UI foundation landed on the frontend-shell owner. Proposed fix at the Day 4 re-estimate: each owner builds the UI for their own slice from the shared design system (already the vertical-slice rule), US-52 (a11y pass) is shared across all five, and US-51 moves to whoever finishes first. Until then treat the owner column as a draft.

**Capacity (estimate):** 12 working days (Nov 13–24) × 5 people = 60 person-days gross. Minus ≈ 20 % for learning, reviews, meetings and integration (≈ 12) and ≈ 4–5 for the human work the benchmark requires (each person ≈ 20 label tasks, ≈ 30 approval decisions, evidence capture) ⇒ roughly **42–45 person-days available for building**.

> **Honest conclusion.** Before the frontend brief the must-build demand was 62.0 days (≈ 30 % over capacity). The brief for an Airbnb-grade UI adds the design system, header/search, and AI/dashboard UI work: **must-build is now 71.0 days (≈ 63 % over the ≈ 43.5-day midpoint), and everything including polish and extensions is 84.5 days — about twice what the team can deliver.** This is an *estimate* (real velocity is unknown until Day 4), but it means we cannot do "everything, polished" by Nov 25. We have to choose now what to protect.

**What the professor actually grades** (Stage 1 RTM): distributed-systems correctness and *evidence* (Core challenges 1–5, Kafka reliability, debate, benchmark, performance, dashboards on real data) and a UI that supports the required journeys (R-3.1, R-7.31). Visual polish is not a graded line; it is a team goal. So:

**Recommended protection order (decision needed from the team):**
1. **Never cut:** Core challenges 1–5; booking + search + AI-debate end-to-end; Kafka envelope/DLQ/idempotency; benchmark; real-data dashboards; evidence.
2. **Design system + hero pages at functional + responsive + accessible level** (ui-spec §13 passes 1–2) — cheap because everything is built from shared components.
3. **Polish (pass 3) and Tier C** only after (1) has evidence: mosaic gallery, drag-to-block calendar, carousel, animations, extensions E1–E3, extras (US-40).

**Levers (apply in this order until demand ≈ capacity):**

| # | Lever | Saves (days) |
|---|---|---|
| L1 | All Tier C stories deferred until Tier A/B are green (polish, extensions, extras) | 13.5 (moves out of the plan) |
| L2 | Dashboards: one page with four tabs, simple charts (no extra filters beyond `trace_id`) — US-08, US-24, US-38, US-51 | ≈ 2.0 |
| L3 | Profiles/messaging/reviews at *API + one plain page* each; messaging by polling instead of push | ≈ 1.5 |
| L4 | Benchmark labeling via CSV + script (no labeling UI); reuse seed templates | ≈ 1.0 |
| L5 | Collaborative live-availability UI (RT-01) → Tier C; saved-list UI dropped (count + toggle only) | ≈ 1.0 |
| L6 | Chair v1: skip the "strongest supporter" challenge; auditor v1 = two rules | ≈ 0.8 |
| L7 | Performance experiments at minimum sample sizes (still reproducible by command) | ≈ 1.0 |
| L8 | US-42/US-52 reduced: compact mobile search sheet and axe/keyboard checks on **three** hero pages only | ≈ 1.0 |

L2–L8 together save ≈ 8.3 days, which still leaves the must-build total around 62.7 days against ≈ 43.5 — so even with every lever the plan only closes if AI-assisted coding and parallel work beat the estimates. **The Day 4 re-estimate is therefore a hard decision point**: if projected A+B is still above ≈ 48, we cut by the protection order above (breadth before depth, UI polish before backend evidence). I'd rather state this now than discover it on Nov 22.

## 3. Sprint plan — waves, not weeks

| Wave | Days (2026) | Goal | Focus per owner | Exit criteria |
|---|---|---|---|---|
| **W0 Foundations** | Thu 11/12 – Fri 11/13 | Approvals, environment, S0 | All: Docker 16 GB, Python 3.12, repo, read Design Pack. M3 US-18, M1 US-09, M2 US-14 (helpers), M4/M5 agent/harness skeletons + seed spike | `docker compose up` healthy; produce→consume→DLQ passes on every laptop |
| **W1 Slices open** | Sat 11/14 – Sun 11/15 | Parallel slice starts against frozen contracts | M1 US-01/02/03; M2 US-11/12 + availability stub; M3 US-19 skeleton; M4 US-25/26; M5 US-33/34; seed data v1 | Each owner has a first vertical path (DB→API→UI stub) in a PR; **Day 4 velocity re-estimate** |
| **W2 Core flows** | Mon 11/16 – Wed 11/18 | Booking + search + debate working | M2 US-13/15; M3 US-19/20/23; M4 US-27/28; M5 US-34/35; labeling (each ≈ 20 tasks) | search→request→approve works locally; chair completes a debate in logs |
| **W3 Integrate** | Thu 11/19 | **Milestone 1** | whole team | Live demo path: guest searches, requests, host approves, status pushes; labels complete; checkpoint #1 (each owner explains their slice) |
| **W4 Depth + AI UI** | Fri 11/20 – Sat 11/21 | AI end-to-end in UI; messaging/reviews; dashboards | M4 US-30/29; M5 US-36/37; M1 US-04/05/07; M3 US-21/22/24 | Debate visible live with approval; dashboards show real data |
| **W5 Evidence** | Sun 11/22 | Measure everything | M2 US-16; M3 US-21/22; M5 US-37 runs/US-38/39; extensions (C) if Tier A green | Raw CSV/logs/offsets saved in `docs/evidence/` |
| **W6 Freeze + polish** | Mon 11/23 – Tue 11/24 | Feature freeze noon 11/23; docs; rehearsal (incl. live-change drill) | all | Demo checklist ticked; checkpoint #2 |
| **Demo** | Wed 11/25 | | | |

**Integration conflict rules:** (1) contracts in `docs/` are frozen after Day 2 — change by PR + message to all; (2) each owner stubs what they depend on (availability stub, pool stub) until the real one lands; (3) shared libraries (`shared/platform`, `shared/event-contracts`) change only via PR reviewed by M3; (4) one `main`, short-lived `feature/<slice>-<topic>` branches, **small PRs (< 400 lines)**, no force-push to `main`; (5) migrations numbered by owner prefix to avoid collisions (`V010__` M1, `V020__` M2, `V030__` M3).

## 4. Team responsibility matrix (contributions page seed, R-2.1)

| Person | Vertical slice (end to end) | Must be able to explain at the demo | Core challenge ownership |
|---|---|---|---|
| Pragnaya (M1) | Identity + communication + analytics ingestion + frontend shell (+ E1 waitlist) | Auth/JWT, messaging, review eligibility, event log & trace view, how the UI gets live updates | — (supports observability) |
| Kshitija (M2) | Property + search + availability + Redis (+ E3 presence) | Search SQL & indexes, availability ledger constraint, cache-aside + namespace invalidation, outbox | **#4 Redis** |
| Akanksha (M3) | Booking + reliability + real-time + platform metrics | Reservation state machine, double-booking guard, offsets/commit/idempotency/outbox, DLQ, consumer groups | **#1 double-booking**, **#2 consumer recovery** |
| Pagya (M4) | AI debate core (+ E2 explainer) | Parser, scoring, disagreement metric, challenges, votes, decision rule, trace isolation | **#3 concurrent debates** |
| Apporva (M5) | Harness + approval + evaluation + AI/perf dashboards | Harness state/plan/guard, timeouts, benchmark protocol & metrics, fairness, versioning | **#5 timeout/partial results** |

## 5. Dependency view (critical path)

`US-18 envelope+Kafka lib` → everything with Kafka. `US-14 outbox` → booking/property events. `US-13 availability` → `US-19 booking`. `US-12 search` + seed → `US-25 parser/pool` → `US-26/27` → `US-28 chair`. `US-34 harness` → `US-28`, `US-35`. `US-37 labels` must finish before the first full benchmark run (R-7.16). **Critical path owner risks:** M3 (US-18 → 19 → 20) and M4/M5 (US-28 ↔ US-34) — pair on those.
