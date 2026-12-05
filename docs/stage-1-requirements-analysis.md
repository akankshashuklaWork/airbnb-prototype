# Stage 1 — Requirements Analysis and Project Scope

**Version:** 3 (consolidated 2026-11-12) · **Status:** APPROVED by the team 2026-11-12 (Python-only backend, Design Pack gating, owner mapping, extensions as drafted) — no code, no cloud resources created
**Source:** professor's `req_doc.docx`, 1–13.15, read in full (the file has no embedded figures — checked).
**Companion files:** [requirements-traceability.md](requirements-traceability.md) (136 requirement rows + 10 "ours, not required" items) · [extensions-proposal.md](extensions-proposal.md) · [project-progress.md](project-progress.md)

---

## 1. Objective

Turn the professor's brief into (a) an unambiguous scope, (b) a classified list of what is mandatory vs. optional vs. our own idea, (c) the five make-or-break engineering challenges, (d) a risk register, and (e) a traceability matrix that every later design, test, and demo artifact points back to — all fitted to a **13-day schedule (demo Wed 2026-11-25)**.

## 2. Project facts and decisions

| Item | Value / decision |
|---|---|
| Team (5) | P1, P2, P3, P4, P5 |
| Today / demo | Thu 2026-11-12 / **Wed 2026-11-25** (13 days) |
| Skills | Everyone knows the technologies superficially → learning is part of the plan (17) |
| AI policy | AI assistance allowed, but the team must understand the project (matches 13.15) |
| Stack (recommended) | **Python 3.12 + FastAPI for every service and worker**; React + TypeScript + Tailwind frontend; MySQL; MongoDB; Redis; Apache Kafka (single local broker, KRaft, Docker); Docker Compose; Locust for load tests (*superseded 2026-11-29: Apache JMeter*); OpenAPI for the API doc. *Rationale:* one backend language means one Kafka client, one DB-driver stack, one test framework, and one envelope-validation library (Pydantic) — it removes cross-language contract drift and roughly halves tool setup for five beginners. FastAPI is mandatory for the AI service anyway; the professor allows any stack for the rest (3.1). |
| LLM | **Local Qwen via Ollama** (`qwen3:8b` and `qwen2:7b` already installed). LLM is used only for (1) Guest Request Parser (output validated by schema, with a rule-based fallback so tests never depend on the model) and (2) Explanation Skill. **All ranking, risk scoring, votes, and the chair's decision rule are deterministic code** → reproducible benchmark; 13.5 ("reproducible from stored messages") and 13.6 ("separate evidence from generated explanation") hold by construction; three concurrent debates don't contend for the model. |
| Repo | P3 creates a private GitHub repo and adds the four others (she runs `gh auth login` herself). Needed for R-2.1 contributions page |
| Deployment | Docker Compose + README (satisfies "deployment instructions"). AWS / Confluent Cloud / GitHub Actions CD are deferred (not in professor's document) |
| Gating | Stages 2–7 are produced as **one Design Pack** (lean SRS, architecture + ADRs, DB design, API + Kafka contracts) on Day 2, reviewed once, then straight into vertical slices (13 days cannot afford six separate approval pauses). *Proposed — approving this document approves this change.* |

**Environment check on this Mac (commands actually run):**

| Tool | Finding | Action |
|---|---|---|
| Docker | 29.6.1, but the Docker VM has only **~8 GB** RAM | Raise Docker Desktop to **16 GB** before Day 2 |
| Python | **3.14.7** (very new; some Kafka/DB packages may lack wheels) | Use **Python 3.12** in a venv (`uv` or `pyenv`) |
| Node | v26 | Fine for the React/Vite frontend |
| Git / gh | installed | `gh auth login` by the user |
| Ollama | installed; `qwen3:8b`, `qwen2:7b` present | Ready |
| Java / JMeter | **neither installed** | Professor allows "JMeter or equivalent" → **Locust** (Python, no Java). *Superseded 2026-11-29: JDK 21 + JMeter 5.6.3 installed and JMeter is the load tool; see `docs/evidence/perf/README.md`.* |

The other four laptops are unverified: each needs Docker (16 GB allocated), Python 3.12, Node, Git, Ollama + `qwen3:8b`. A teammate with limited RAM can share one running stack or use a slimmer compose profile.

## 3. Requirements summary (what the document asks for)

| Area | Content |
|---|---|
| Deliverables | 5: **A** API design doc · **B** working system + deployment instructions · **C** analytics dashboards · **D** performance & scalability report · **E** presentation + live demo |
| Team | ≤5; each member owns one end-to-end vertical slice and must explain an integration area |
| Entities | 7 with minimum attributes: Guest, Host, Property, Reservation, Message/Conversation, Review, Availability block |
| REST endpoints | **40 named REST endpoints + 1 WebSocket** across 7 services (User 8 · Property 7 · Booking 7 · Messaging 5 · Review 4 · Analytics 6 · AI 3 + WS), plus AI approve/reject (required by 7.4, unnamed) |
| Kafka | Topic per domain event; consumer groups; one shared 7-field JSON envelope validated before publish and after consume; DLT; retries; idempotency; ≥1 UI→Kafka→DB→UI workflow; rejected-message count reported |
| AI | 6 mandatory agents/skills (+ optional Travel Coach), 5 AI topics, 3-round debate, FastAPI + WebSocket, human-in-the-loop, harness (plan/reflect/self-improve) |
| Evaluation | 50-request benchmark (≥4 categories, ≥200 properties), 2 labelers + adjudication, 4 system configs + human ceiling, ≥30 human approval decisions, 3+3+1 qualitative cases |
| Dashboards | 4 (Guest, Host, Platform, AI) from real DB rows, Kafka events, logs, AI traces; filterable by trace_id |
| Performance | 6 experiments: search, booking e2e, AI debate, Kafka scaling, DB indexing, failure recovery |
| Reliability | 7 bullets (10) incl. one test each: service outage, consumer restart, duplicate event, malformed event, unavailable-date conflict |
| Extra (13) | 12 "anti vibe-coding" features (5 mandatory core), evidence pack, verification rule, 3 team-original extensions |

## 4. Scope and classification

| Class | Items |
|---|---|
| **M — Mandatory** | 3-tier architecture · 7 services with the named endpoints · 7 entities · all guest/host features (5) · Kafka (topics, groups, envelope, DLT, retries, idempotency) · MySQL + MongoDB with scripts/indexes/samples · Redis cache + invalidation · 6 AI agents + 3-round debate over Kafka · FastAPI + WebSocket · harness · benchmark + approval study + qualitative cases · 4 dashboards · 6 performance experiments · 10 reliability tests · **5 core challenges** · submission checklist · live-change-request readiness |
| **T — Team-selected** (we do all six, small) | 13.3 availability conflicts · 13.4 real-time booking state · 13.5 disagreement (≈M via 7.2) · 13.6 explainable comparison · 13.7 fairness tests · 13.8 search-strategy experiment |
| **O — Optional** | Travel Coach (not built) |
| **X — Team-original** | 3 extensions, **to be built at minimum depth** (E1 Waitlist with Auto-Offer, E2 "Why Not This Property?", E3 Live Viewer Presence — see `extensions-proposal.md`) |
| **P — Ours, not required** | *Keep:* Python/FastAPI, React+TS+Tailwind, Docker, lean CI, OpenAPI, Locust. *Defer:* Confluent Cloud, GitHub Actions CD, AWS deployment/observability |

### Effort tiers for the 13-day schedule

| Tier | What | Rule |
|---|---|---|
| **A — never cut** | Five core challenges · booking end-to-end via Kafka + live status (R-6.10) · envelope validation + DLT + retries + idempotency · search + Redis · 3-round debate over Kafka + FastAPI + WebSocket + human approval + persisted traces · benchmark + baseline + ≥30 approvals · 4 dashboards (real data, trace filter) · lean perf experiments · API doc + DB scripts + contributions page | Build first; evidence for each |
| **B — minimum depth** | Profiles, property CRUD, messaging (send/list only), reviews (create/list/respond), host availability UI, dashboards (one page, 4 tabs, simple charts) | Endpoints work; plain UI |
| **C — small** | 13.3–13.8 items (fairness: 3 adversarial cases; comparison: one weight change; self-improvement: one accepted + one rejected version; search strategy: MySQL-indexed vs Redis-cached), **extensions E1–E3** | After the related Tier A slice works |
| **D — cut** | Travel Coach · AWS · Confluent Cloud · CD · gRPC · image uploads · mobile polish | List under "limitations" |

**Honest assessment:** the mandatory scope is realistically 6–10 weeks of work for five beginners; in 13 days it works only with depth cuts, one backend language, parallel work from Day 2, and nothing built that isn't traceable to a graded line. Marks sit in **demonstrations and evidence** (13.13/13.15), not breadth of CRUD. **Cut order if behind:** Tier C extensions (E3 → E2 → E1) → other Tier C → Tier B depth → third-agent polish. Tier A is never cut.

## 5. The five mandatory engineering challenges (13.14)

| # | Challenge | What must be *shown* | Candidate approach (final choice recorded as an ADR in the Design Pack) | Rejected alternatives to document |
|---|---|---|---|---|
| 1 | **Concurrent double-booking prevention** (R-13.1) | Concurrent test → one success, one rejection, DB state, trace IDs | Kafka key `property_id` serialises booking events per property **plus** a DB-enforced guard: transactional check with row lock on the property's calendar, and a unique constraint on confirmed (property, night) so the DB rejects overlap even if app logic is wrong | Optimistic version column only (retry storms); reservation holds with TTL (extra state machine); app-level lock (not distributed) |
| 2 | **Kafka consumer failure & recovery** (R-13.2) | Stop consumer after event published; restart; no duplicate; offsets, retries, idempotency records, final DB state; before- vs after-write analysis | Manual offset commit **after** DB commit; `processed_events(idempotency_key)` unique row in the *same* MySQL transaction as the reservation write; bounded retry with backoff → DLT | Auto-commit offsets (loses events on crash); exactly-once transactions (Kafka→MySQL not covered, complex) |
| 3 | **Three concurrent debates, trace isolation** (R-13.11) | 3 simultaneous debates; no cross-contamination; per-trace audit | Partition key = `trace_id` on all AI topics; consumers filter by `trace_id`; chair keeps per-trace state; each analysis agent in its own consumer group so all see `ai.requests` | One topic per debate (topic explosion); shared in-memory chair state |
| 4 | **Redis cache invalidation, measured** (R-13.9) | Hit, miss, host price/availability change → no stale read, speedup, invalidation cost, behavior with Redis down | Cache-aside with short TTL; key = normalised filter hash; invalidate on `property.updated` / `availability.updated`; MySQL fallback when Redis errors; guard against read-repopulate race | Write-through (couples writes to cache); TTL-only (stale reads); `KEYS *` deletion (O(N)) |
| 5 | **Agent timeout & partial results** (R-13.10) | One agent delayed/killed; deadline detected; missing agent recorded; result with limitation/dissent note; latency + quality effect | Per-round deadline in chair state machine; quorum rule (≥2 of 3 analysis agents); late messages recorded but ignored | Wait forever; fail whole debate on any miss |

## 6. Required inventory

### 6.1 Services (REST) — names must be preserved verbatim; all `POST` except where marked
- **User:** /guests/create, get, update, delete, search · /hosts/create, get, update
- **Property:** /properties/create, get, update, delete, search, save, availability
- **Booking:** /bookings/request, get, byProperty, byGuest, approve, decline, cancel
- **Messaging:** /threads/open, get, byUser · /messages/list, send
- **Review:** /reviews/create, get, byProperty, respond
- **Analytics & Logging:** POST /events/ingest · GET /analytics/properties/top, funnel, geo, host/dashboard, guest/dashboard
- **AI Agent (FastAPI):** POST /ai/requests · GET /ai/tasks/{task_id} · GET /ai/results/{task_id} · WS /ai/tasks/{task_id}/stream · plus `POST /ai/tasks/{task_id}/approve` and `/reject` (names ours; edit = approve with edited text)

### 6.2 Kafka topics
- **From the professor:** `property.viewed`, `property.saved`, `booking.requested`, `booking.approved`, `booking.cancelled`, `message.sent`, `review.created` (examples) · `ai.requests`, `debate.round.0`, `debate.round.1`, `debate.round.2`, `ai.results` (mandatory). `payment.completed` is listed as an example but not implemented (see 10, G3).
- **Likely additions (ours, justified in the Design Pack):** `booking.declined`, `booking.confirmed/rejected`, `property.updated`, `availability.updated`, `<topic>.dlq`, and extension topics (`waitlist.*`).

### 6.3 Databases
- **MySQL (transactional):** guests, hosts, properties, availability/calendar nights, reservations, reservation status history, saved properties, idempotency (`processed_events`), waitlist entries (E1), auth credentials.
- **MongoDB (flexible):** reviews, threads and messages (decided in Design Pack ADR-007), event/trace log, AI task traces, plans, debate messages, votes, approvals, feedback, agent-version registry.

### 6.4 Redis
Property-search + availability cache (R-13.9); viewer presence (E3). Nothing else without justification.

### 6.5 AI agents
Guest Request Parser · Booking Assistant Chair · Property Matching Agent · Review and Risk Agent · **third analysis agent (ours): Value & Convenience Analyst** (price-per-quality, location/amenity fit — a natural source of disagreement with Matching and Risk) · Fairness and Bias Auditor · Explanation Skill.

### 6.6 Dashboards / experiments / reliability tests
See RTM 8, 9, 10 (R-8.*, R-9.*, R-10.*).

## 7. Team-original extensions (13.14)

The professor requires three **original** features, each with purpose, user benefit, required services/technologies, implementation challenges, and feasibility — and the team has decided to **build** them. Draft write-ups are in [extensions-proposal.md](extensions-proposal.md): **E1 Waitlist with Auto-Offer** (P1), **E2 "Why Not This Property?" explainer** (P4), **E3 Live Viewer Presence** (P2). The team must edit them into its own words. Alternates are listed there. Build window: Days 9–11, minimum viable depth, each with a repro script and test (R-13.13).

## 8. How Redis, Kafka, MySQL, MongoDB, and FastAPI interact

```
                    ┌──────────────────────────── React client (guest / host UI) ───────────────────────────┐
                    │  REST (sync)                                  ▲ WebSocket push (status, debate stream) │
                    ▼                                               │                                        │
  ┌─────────────────────────────────────┐              ┌────────────┴──────────────┐
  │ FastAPI services (API tier)         │              │ Realtime gateway (WS)      │◄──── consumes Kafka
  │ user · property · booking ·         │              │ + AI service WS stream     │
  │ messaging · review · analytics      │              └────────────▲──────────────┘
  └───┬───────────┬──────────┬──────────┘                           │
      │ read/write│ cache-   │ produce events                       │ consume
      ▼           │ aside    ▼                                      │
   ┌───────┐   ┌──────┐   ┌───────────────── Apache Kafka ────────────────────────────┐
   │ MySQL │   │Redis │   │ booking.* property.* message.* review.*                    │
   │ (ACID)│   │cache │   │ ai.requests · debate.round.0/1/2 · ai.results · *.dlq      │
   └───▲───┘   └──────┘   └───▲───────────────────────────▲────────────────────────▲──┘
       │ txn writes           │ consume (consumer groups)  │ publish/consume         │ consume
  ┌────┴───────────────┐  ┌───┴────────────┐   ┌───────────┴─────────────┐  ┌───────┴─────────┐
  │ Booking worker     │  │ Analytics/log  │   │ AI service + agent       │  │ Notification    │
  │ (validates avail., │  │ consumer       │   │ workers (parser,         │  │ worker          │
  │ idempotent write)  │  │                │   │ matcher, risk, 3rd,      │  │                 │
  └────────────────────┘  └───────┬────────┘   │ auditor, explainer,      │  └─────────────────┘
                                  │            │ chair + harness)         │
                                  ▼            └───────────┬──────────────┘
                              ┌────────┐                   ▼
                              │MongoDB │◄── traces, debate rounds, votes, approvals, reviews, event log
                              └────────┘
```

**Flow examples**
1. **Booking (sync + async):** UI → `POST /bookings/request` (API validates, publishes `booking.requested` with `idempotency_key`, returns `202` + `reservation_id`) → Kafka → **booking worker** opens a MySQL transaction, checks availability, inserts reservation, records the idempotency key *in the same transaction*, commits, then commits the Kafka offset → publishes outcome event → notification worker pushes status over WebSocket → UI updates. The analytics consumer logs every hop with the same `trace_id` into Mongo.
2. **Search:** UI → Property Service → Redis (hit → return; miss → MySQL indexed query → store with TTL). `property.updated` / `availability.updated` invalidate affected keys.
3. **AI debate:** UI → `POST /ai/requests` (FastAPI creates `trace_id`, persists task, publishes `ai.requests`) → parser + 3 analysis agents consume independently → each publishes to `debate.round.0` → chair (per-trace state machine) detects disagreement → `debate.round.1` challenges (auditor always challenged) → agents answer/vote on `debate.round.2` → chair applies decision rule → `ai.results`; FastAPI streams each Kafka message to the UI over WebSocket and persists every message in Mongo; a human approves/edits/rejects via the approval endpoint.

## 9. Recommended architecture (summary — full design in the Design Pack)

- **Service per bounded context**, each with its own model + data access layer; no cross-service DB access (use REST or consume events). Seven logical services plus workers split from APIs where async is needed (booking worker, analytics consumer, notification/realtime gateway, AI agent workers).
- **Local single-node Kafka (KRaft, Docker)**: free, reproducible, enough to show groups/offsets/lag.
- **MySQL = source of truth for reservation/availability state. MongoDB = flexible/append-only records. Redis = disposable** — the system must be correct with Redis down.
- **Shared contracts package** (`shared/event-contracts`): one JSON Schema + Pydantic model for the envelope and topic registry; the frontend gets generated TypeScript types.
- **Deterministic core, LLM at the edges** (see 2).

## 10. Ambiguities in the professor's document and how we resolve them

These resolutions replace asking the instructor; the final report and demo should state them openly. Anything marked ✱ is worth a one-line instructor confirmation if the team gets a chance (draft email available on request).

| ID | Issue | Our resolution |
|---|---|---|
| G1 | Two sections both numbered 13.14 | Cosmetic; ignore |
| G2 ✱ | 7.4 needs AI approve/reject endpoints; 6 doesn't name them | `POST /ai/tasks/{task_id}/approve`, `/reject` |
| G3 ✱ | `payment.completed` example topic, no payment feature | No payments; topic not implemented (optional mock step only if time remains) |
| G4 | No auth spec; Host has `access_level`; "unauthorized actions" must error | Signed token (JWT) with guest/host roles + ownership checks; no OAuth/password reset |
| G5 | Reservation lifecycle / cancellation "project rules" undefined | `PENDING → CONFIRMED / DECLINED / CANCELLED / EXPIRED`; many PENDING allowed, **only one CONFIRMED per property-night**; finalised in the Design Pack |
| G6 | Third analysis agent unspecified; is Auditor in Round 0? | Third = Value & Convenience Analyst; Auditor acts from Round 1 and must be switchable off for the "without Bias Auditor" benchmark row |
| G7 ✱ | "Mean rank of human top choice" when it's outside the returned top 10 | Rank within the full ranked list; if absent, rank N+1 and also report miss rate |
| G8 | P@10 = R@10 if relevant set is exactly 10 | Adjudicated relevant set ≤10 and variable; protocol fixed before labeling |
| G9 | Timeouts/retries unspecified | Per-round deadline ≈10 s, max 3 retries with exponential backoff; justified in an ADR |
| G10 ✱ | Is AWS deployment expected? | No; Docker Compose + README (Deliverable B asks for "deployment instructions") |
| G11 | Benchmark pool | Synthetic but realistic fixed pool of ≥200 properties with seeded tensions (cheap-but-risky listings, hidden gems) |

## 11. Mapping requirements to the 14 stages

| Stage | Professor requirements covered |
|---|---|
| 1 Requirements | R-13.14a (extensions), RTM itself |
| 2 SRS | All M rows → measurable criteria; R-5.2.4 rules |
| 3 Stories/ownership | R-2.1, R-13.14b, contributions page (checklist #11) |
| 4 UI/UX | R-3.1, R-5.*, R-7.31, R-13.4 UI, R-1.4 |
| 5 Architecture | R-1.*, R-3.1–3.5, R-6.8–6.9, R-7.12, ADRs for R-13.1/13.2/13.11, R-8.6 |
| 6 Databases | R-3.6–3.10, R-4.*, R-10.5–10.6, R-13.1/13.3 design |
| 7 API + events | R-2.A, R-6.1–6.7, R-6.12–6.14, R-7.25, R-10.1–10.2 |
| 8 Repo/env | R-2.B (deployment instructions), P-3, P-4, P-6 |
| 9 Vertical slices | R-4/5/6 features, R-6.10, R-10.*, R-13.3, 13.4, extensions |
| 10 Redis | R-13.9, R-13.8, R-9.1, R-9.5 |
| 11 Kafka + AI | R-6.8–6.17, R-7.*, R-13.2, 13.5–13.7, 13.10, 13.11 |
| 12 Docker | R-2.B, P-3, P-4 |
| 13 Testing/perf/CI | R-2.D, R-9.*, R-10.7, R-6.16–6.17, checklist #10, P-6 |
| 14 Dashboards/demo | R-2.C, R-2.E, R-8.*, R-11.1, R-13.12, R-7.41 (AWS deferred) |

> Dashboards (R-8.*) sit in Stage 14 of the plan but depend on events from every slice. **Each slice emits trace-ID'd events from day one and ships its own dashboard panel**; S12 becomes assembly.

## 12. Team ownership (draft — the person↔role mapping is arbitrary; swap by interest)

| Role | Person | Vertical slices | Core challenges / features | Dashboard panel | Extension |
|---|---|---|---|---|---|
| **M1 Identity & Communication** | P1 | S1 profiles, S10 messaging, S11 reviews, analytics ingest (`/events/ingest`) | — (supports R-8.6) | Guest dashboard | E1 Waitlist |
| **M2 Property & Search** | P2 | S2 listings, S3 search, S4 Redis, S5 availability | **#4 Redis**, 13.3, 13.8 | Host pricing/rating | E3 Presence |
| **M3 Booking & Distributed Reliability** | P3 | S6 reservation, S7 approve/decline/cancel, S8 double-booking, S9 consumer recovery, realtime gateway; owns `shared/event-contracts` | **#1 double-booking**, **#2 consumer recovery**, 13.4 | Host funnel/occupancy; Platform Kafka panels | — |
| **M4 AI Debate Core** | P4 | S13 parser + matching, S14 debate (agents, chair, protocol, WS stream, debate UI) | **#3 concurrent debates**, 13.5, 13.6 | AI timeline/votes | E2 Why-not |
| **M5 Harness, Evaluation & Quality** | P5 | S15 approval + trace UI, S16 harness/reflection/self-improvement, benchmark + evaluation, Locust experiments | **#5 timeout**, 13.7 | AI precision/recall/approval | — |

Cross-cutting: M3 owns the Kafka/envelope library; M1 owns docker-compose; M5 owns the perf harness. **Everyone** writes tests for their own slice and must be able to explain one integration area (R-2.1, R-13.15). Commits stay under the person who understands the code — the contributions page maps commits to owners.

## 13. Slice order and critical dependencies

**S0 (added): walking skeleton** — compose with MySQL, Mongo, Redis, Kafka; shared envelope schema + validators; one dummy producer→consumer→DLT; event-log writer; lint. *Everything depends on this.* Then S1…S16 in the proposed order, with these dependencies:

| Dependency | Why it matters |
|---|---|
| S0 → everything | No slice can emit/consume events before envelope + broker exist |
| S2 + S5 → S13 | Agents need a realistic property pool (≥200) with availability |
| S11 reviews (Mongo) → S14 Risk agent | Risk agent needs cancellation/complaint/response-rate data |
| S6 → S8 → S9 | Double-booking & recovery are properties of the booking worker |
| S3 → S4 | Cache wraps search; baseline latency must be measured before caching |
| Labeling → S14 evaluation | Labels must exist **before** the system runs (R-7.16) → start early, in parallel |
| Events from day one | Retrofitting trace-ID'd events breaks R-8.6 |
| S15/S16 | Stub harness hooks (plan/state/validation) in S14 while it is small |

**Seed data is a first-class deliverable:** a generator for ≥200 properties/reviews/hosts with *deliberate tensions* — otherwise agents never disagree and R-7.14 fails.

## 14. 13-day plan (demo Wed 2026-11-25)

| Day | Date | Plan |
|---|---|---|
| 1 | Thu 11/12 | Approve Stage 1; create GitHub repo; confirm owners; Docker → 16 GB, Python 3.12, Ollama check on every laptop |
| 2 | Fri 11/13 | Design Pack drafted + reviewed; **S0 walking skeleton** |
| 3–4 | Sat–Sun 11/14–15 | S0 finished; **seed generator (≥200 properties, 50 requests)**; labeling protocol fixed; slices start in parallel: S1+S2, S6 skeleton, parser+matcher, harness skeleton |
| 5–7 | Mon–Wed 11/16–18 | S3+S4 · S5/S6/S7 · S8 · S9 · S14 debate · labeling (≈20 tasks each) |
| 8 | Thu 11/19 | **Integration milestone 1:** search → book via Kafka → host approves, status pushed live; **labels complete**; first understanding checkpoint |
| 9–10 | Fri–Sat 11/20–21 | S15 approval UI + debate visualization · S16 harness/reflection · thin messaging + reviews · dashboard panels · extensions start |
| 11 | Sun 11/22 | Benchmark runs · ≥30 approval decisions (real humans) · Locust runs · failure drills with evidence · extensions finish |
| 12 | Mon 11/23 | **Feature freeze at noon.** Evidence capture, API doc, contributions page; second understanding checkpoint |
| 13 | Tue 11/24 | Live-change drill (R-13.12); slides; buffer |
| 14 | Wed 11/25 | **Demo** |

## 15. Risk register

| ID | Risk | L | I | Mitigation | Early signal |
|---|---|---|---|---|---|
| RK1 | **Scope** — 40 endpoints + 4 dashboards + AI + evaluation + 5 core challenges + 3 extensions in 13 days | H | H | Tiers (4); cut order; freeze Day 12 noon; parallel owners | Milestone 1 slips past Day 8 |
| RK2 | Kafka learning curve / local infra instability | M | H | S0 spike; single KRaft broker; health checks; 16 GB Docker | Skeleton not green by Day 3 |
| RK3 | Double-booking race under some interleavings (gap locks, deadlocks) | M | H | DB-enforced uniqueness + txn + per-property keying; stress test with 50–100 concurrent requests | Spike Day 3 |
| RK4 | Dual-write inconsistency (DB commit vs Kafka publish) | M | H | Offset commit after DB commit; idempotency in same txn; outbox only if needed | Before/after-write failure drill |
| RK5 | Debate always agrees / LLM non-determinism | H | H | Seeded tensions; deterministic scoring; LLM only for text; log all LLM I/O | Disagreement rate on a 10-request pilot |
| RK6 | Benchmark labeling slow and must precede system runs | H | H | Protocol first (G7/G8); candidate pre-filter script; 100 tasks / 5 people ≈ 20 each; done by Day 8 | Time to label first 5 requests |
| RK7 | Trace cross-contamination under 3 concurrent debates | M | H | Key by `trace_id`; per-trace state; contamination test | Spike with 3 fake debates |
| RK8 | Redis stale-read race; Redis-down behavior | M | M | Short TTL / versioned keys / fallback; test both | Concurrent update + read test |
| RK9 | Kafka → WebSocket → browser path flaky/slow | M | M | Single gateway; reconnect + replay from stored events; measure latency | Spike Days 3–4 |
| RK10 | Contract drift between services | L | M | Single Pydantic envelope in `shared/`; contract tests | Contract test red |
| RK11 | Team coordination / uneven workload; teammates not understanding their slice | M | H | Frozen contracts; PR reviews; checkpoints Day 8 and 12; "defend it" cards | Owner can't explain slice at checkpoint |
| RK12 | Evidence not reproducible | L | H | Every test has a script; outputs saved under `docs/evidence/`; never hand-edit numbers | Evidence checklist per slice |
| RK13 | Local LLM latency/availability (50 requests × configs + demo) | M | M | Deterministic fallback parser; cache LLM outputs per request; run LLM only at parse/explain | Seconds per parse in pilot |
| RK14 | Machine limits (Docker memory; teammates' laptops) | M | M | 16 GB Docker; lean images; shared stack option | `docker stats` Day 1–2 |
| RK15 | Demo-day failure of live concurrency/failure scenes | M | H | One-command drill scripts; backup recordings (backup only — video alone is invalid per R-13.15) | Live-scene failures |

## 16. High-risk components to prototype first (Days 2–4)

1. **Kafka + envelope + DLT in Python** (RK2, RK4, RK10)
2. **Double-booking under concurrency in MySQL** (RK3)
3. **Chair state machine: collect-N-with-deadline, keyed by `trace_id`, three concurrent debates** (RK7, 13.10)
4. **Kafka → WebSocket → browser push** (RK9)
5. **Pilot disagreement: 10 requests × 3 agents on seed data** (RK5)
6. **Labeling protocol + 5-request dry run** (RK6)

## 17. How we make sure everyone understands the project

- Each slice gets a **one-page concept brief** (`docs/learning/…`) *before* code — what it is, why the professor wants it, what breaks without it, 3 self-check questions. First briefs: Kafka & consumer groups, idempotency, MySQL transactions/locking, cache-aside.
- Code is built in small steps with a stated "why"; owners re-explain their slice to the team at the Day 8 and Day 12 checkpoints.
- Every slice ends with a **"defend it" card**: chosen design, one rejected alternative, the observed trade-off, and the likely professor follow-up (this is what 13.15 grades).

## 18. Stage 1 completion checklist

- [x] Full document read (1–13.15)
- [x] Requirements classified M / T / O / X / P (RTM: 136 rows)
- [x] Five core challenges with evidence expectations
- [x] Services, endpoints (40 + WS), topics, DBs, Redis, agents inventoried
- [x] Risk register, ambiguity resolutions, spike list
- [x] Team roster, owner mapping (draft), extensions drafted, 13-day plan
- [x] Local environment checked on this Mac
- [x] **Team approval of this document** (2026-11-12)
- [ ] Before Day 2: Docker memory → 16 GB on all laptops; GitHub repo created; Python 3.12 installed

**Next — Design Pack (Stages 2–7 combined → `docs/requirements.md`, `architecture.md`, `database-design.md`, `api-specification.md`, `kafka-event-contracts.md`, `architecture-decisions.md`):** turns each M/T row into a numbered requirement with measurable acceptance criteria and a linked test, fixes the business rules left open (reservation lifecycle, timeouts, auth), and freezes the API and event contracts so five people can build in parallel without conflicts.
