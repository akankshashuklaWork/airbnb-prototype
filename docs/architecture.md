# System Architecture (Design Pack — Stage 5)

**Status:** DRAFT v1 for team review · **Traces to:** R-1.1–1.3, R-3.1–3.5, R-6.8–6.9, R-7.2–7.13, R-7.32–7.38, R-8.6 · Decisions and rejected alternatives: [architecture-decisions.md](architecture-decisions.md) · Contracts: [api-specification.md](api-specification.md), [kafka-event-contracts.md](kafka-event-contracts.md), [database-design.md](database-design.md)

## 0. Ten ideas to understand before you read the rest (learning path)

1. **Synchronous vs asynchronous.** REST = ask and wait for the answer. Kafka = drop a message in a mailbox; whoever owns that mailbox handles it later. We use REST when the user needs an immediate answer, Kafka when work can finish later or several services care.
2. **A topic is a log, not a queue.** Messages stay for 7 days; each *consumer group* remembers its own position (offset). That is why a restarted consumer can continue where it stopped (Core #2).
3. **Consumer group = one logical reader.** Instances with the same group id *share* the work (each partition goes to one instance). Instances with *different* group ids *each* get every message.
4. **Partition key = ordering.** Messages with the same key land in the same partition and keep their order. Key `property_id` ⇒ bookings for one property are handled one after another. Key `trace_id` ⇒ one debate's messages stay together (Core #3).
5. **At-least-once delivery ⇒ duplicates happen.** So every handler must be **idempotent**: handling the same message twice must equal handling it once (`processed_events` table, unique constraints).
6. **The database is the final judge.** Application code can have bugs and races; a PRIMARY KEY on `(property_id, night)` cannot be double-booked no matter what (Core #1).
7. **Transactional outbox.** Write the event into the DB in the *same transaction* as the business change; a relay publishes it afterwards. No "saved but never announced" window.
8. **Cache-aside + invalidation.** Read cache first; on miss read MySQL and store. When data changes, make old cache entries unreachable. Redis may disappear at any time and the system must still be correct (Core #4).
9. **Agents are small workers talking only through Kafka.** The *chair* collects opinions, challenges disagreement, counts votes, with deadlines so a missing agent cannot hang the debate (Core #5).
10. **Evidence beats claims.** Every claim in the demo is backed by a script that produces raw logs, offsets, DB rows and trace IDs.

---

## 1. Logical architecture

```mermaid
flowchart LR
  subgraph T1[Tier 1 — Client]
    UI[React + TypeScript + Tailwind<br/>guest · host · dashboards · AI debate view]
  end
  subgraph T2[Tier 2 — Services & Kafka]
    US[user-service]:::api
    PS[property-service]:::api
    BS[booking-service API]:::api
    MS[messaging-service]:::api
    RS[review-service]:::api
    AS[analytics-service]:::api
    AI[ai-api FastAPI REST+WS]:::api
    RT[realtime-gateway WS]:::api
    K[(Apache Kafka<br/>21 topics + 21 DLQs)]
    BW[booking-worker<br/>+ outbox relay]:::wrk
    WW[waitlist-worker]:::wrk
    PW[property-worker<br/>cache-invalidator · rating-updater · outbox relay]:::wrk
    UW[user-worker<br/>user-counter]:::wrk
    RW[review-worker<br/>reservation-facts]:::wrk
    AL[analytics-logger]:::wrk
    AG[Agents: parser · matcher · risk · value · auditor · chair · explainer · recorder]:::agent
  end
  subgraph T3[Tier 3 — Persistence]
    MY[(MySQL<br/>user_db · property_db · booking_db)]
    MO[(MongoDB rental_mongo)]
    RE[(Redis)]
  end
  OL[[Ollama / Qwen on host]]
  UI -- REST --> US & PS & BS & MS & RS & AS & AI
  UI <-- WebSocket --> RT
  UI <-- WebSocket --> AI
  US & PS & BS & MS & RS & AS & AI --> MY
  MS & RS & AS & AI --> MO
  PS <--> RE
  RT <--> RE
  BS & PS & MS & RS & AS -- produce --> K
  K -- consume --> BW & WW & PW & UW & RW & AL & RT
  BW -- REST: availability --> PS
  AG <--> K
  AI -- produce/consume --> K
  AG --> MO
  AG -- tool call: pool search --> PS
  AG -.LLM parse/explain only.-> OL
  classDef api fill:#e8f0fe,stroke:#4a6fa5; classDef wrk fill:#fdf3e0,stroke:#b8860b; classDef agent fill:#f3e8ff,stroke:#7e57c2;
```

*Blue = REST/WS APIs, amber = Kafka workers, purple = AI agent workers.* Each box is its own **process/container** with its own entry point; APIs and workers are separate (R-3.5).

## 2. Service catalogue

| Service (process) | Responsibilities | Owns (data) | Kafka produces → | Kafka consumes ← | Calls (REST) | Owner |
|---|---|---|---|---|---|---|
| **user-service** | Guest/host CRUD, login (JWT) | MySQL `user_db` | — | — | — | M1 |
| **user-worker** | Keep guest counters correct | `user_db.guests` counters | — | `property.saved`, `booking.approved`, `booking.cancelled` | — | M1 |
| **property-service** | Listings, search (cached), saves, availability ledger (QUERY/BLOCK/UNBLOCK/RESERVE/RELEASE) | MySQL `property_db`; Redis keys `search:*`, `presence:*` | `property.saved`, `property.updated`, `availability.updated` (via outbox) | — | — | M2 |
| **property-worker** | Outbox relay; cache invalidation safety net; rating updates | `property_db` | (relay publishes outbox) | `property.updated`, `availability.updated`, `review.created` | — | M2 |
| **booking-service** (API) | `/bookings/*`, `/waitlist/*`; publish `booking.requested`; approve/decline/cancel transactions | MySQL `booking_db` | `booking.requested` (direct), `booking.approved/declined/cancelled` (outbox), `waitlist.joined` | — | property-service `/properties/availability`, `/properties/get` (internal token) | M3 (+M1 waitlist) |
| **booking-worker** | Consume `booking.requested`; validate; idempotent write; instant-book; outbox relay; AI-approval replica | `booking_db` | `booking.pending/rejected/approved` (outbox) | `booking.requested`, `ai.results` (approval) | property-service `/properties/get`, `/properties/availability` | M3 |
| **waitlist-worker** (E1) | Reconciles released stays, issues FIFO offers, expires holds | `booking_db.waitlist_entries` | `waitlist.offered`, `waitlist.expired` | `booking.cancelled`, `availability.updated`, `waitlist.expired` | property-service RESERVE/RELEASE | M1 |
| **messaging-service** | Threads, messages | Mongo `threads`, `messages` | `message.sent` | — | user-service `/hosts/get`, `/guests/get` (validate participants) | M1 |
| **review-service** | Reviews + host responses | Mongo `reviews`, `reservation_facts` | `review.created`, `review.responded` | `booking.approved`, `booking.cancelled` (via review-worker) | — | M1 |
| **analytics-service** (API) | `/events/ingest`, dashboard queries, trace view | Mongo `event_log`, `step_log`, `property_features` (reads); Kafka admin API for lag | `property.viewed` | — | — | M1 + panel owners |
| **analytics-logger** | Persist every Kafka message to `event_log` | Mongo `event_log` | — | all topics + DLQs | — | M3 (platform) |
| **ai-api** (FastAPI) | `/ai/*`, WS stream, approval endpoints, harness state API | Mongo `ai_tasks`, `approvals`, `feedback`, `agent_versions` | `ai.requests.created`, `ai.results.approval` | all AI topics (per-instance group, WS fan-out) | — | M5 (+M4) |
| **agent-parser** | Parse NL request (LLM + rules fallback); build pool snapshot (tool call) | Mongo `property_pools` | `ai.requests.parsed` | `ai.requests` | property-service `/properties/search`; reads `property_features` | M4 |
| **agent-matcher / risk / value** | Round 0 independent rankings; Round 2 responses + votes | — (stateless; read pool snapshot) | `debate.round.0.*`, `debate.round.2.*` | `ai.requests`, `debate.round.1` | — | M4 |
| **agent-auditor** | Fairness/bias audit; Round 2 response + vote | — | `debate.round.2.*` | `debate.round.1` | — | M5 |
| **agent-chair** | Plan, collect opinions with deadlines, disagreement metric, challenges, vote count, decision rule, final result, availability re-check | Mongo `ai_plans`, `ai_tasks` (state) | `debate.round.1.challenge`, `ai.results.final` | `ai.requests`, `debate.round.0`, `debate.round.2` | property-service `/properties/availability` QUERY (tool call) | M4 |
| **agent-explainer** | Plain-language explanation from evidence (LLM, template fallback) | — | `ai.results.explained` | `ai.results` | Ollama | M4 |
| **ai-recorder** | Sole writer of `debate_messages` | Mongo `debate_messages` | — | all AI topics | — | M5 |
| **realtime-gateway** | WebSocket push of booking/availability/message/waitlist events; presence (E3 counter) | Redis presence keys | none | booking.*, availability.updated, property.updated, message.sent, waitlist.offered, waitlist.expired | none | M3 |
| **frontend** | Guest/host UI, dashboards, debate view | — | — | — | all APIs, both WS | all (shell: M1) |

**Error handling & recovery rules common to all services:** shared lib (`shared/`) provides structured logging with `trace_id`, error→HTTP mapping (1.1 of API spec), envelope validation, bounded retry, DLQ publisher, outbox relay, idempotency helpers and the `step_log` writer — so five people do not re-invent these five different ways.

## 3. Synchronous vs asynchronous boundaries

| Interaction | Style | Reason |
|---|---|---|
| Browse/search/get, profile CRUD, messages list | **Sync REST** | User needs the answer now |
| Booking *request* | **Async (REST 202 → Kafka → worker)** | Required async workflow (R-6.10); serialises per property; absorbs bursts; retry/DLQ |
| Host approve/decline/cancel | **Sync REST** that commits in one DB transaction and publishes via outbox | Host needs an immediate definitive answer (409 on conflict); the DB constraint is the guard |
| Booking-worker → property availability | Sync REST (service token) inside the consumer | Needs a definitive yes/no from the ledger owner; failure ⇒ retry/DLQ (service-outage test) |
| Status updates to UI | **Kafka → gateway → WebSocket** | Real-time without polling (R-6.1, 13.4) |
| Counters, rating, cache invalidation, analytics, waitlist | **Async consumers** | Not on the user's critical path |
| AI debate | **100 % Kafka between agents** | R-1.3: no agent-to-agent HTTP. Agents may call *data services* (pool search, availability check) as tool calls — recorded in the trace |

## 4. Booking flow (Core #1, #2, R-6.10)

```mermaid
sequenceDiagram
  autonumber
  participant UI as React UI
  participant BA as booking-service API
  participant K as Kafka
  participant BW as booking-worker
  participant PS as property-service
  participant BD as MySQL booking_db
  participant GW as realtime-gateway
  UI->>BA: POST /bookings/request (Idempotency-Key)
  BA->>K: booking.requested (key=property_id, trace_id)
  BA-->>UI: 202 PROCESSING + reservation_id
  K->>BW: booking.requested
  BW->>BW: validate envelope; check processed_events
  BW->>PS: POST /properties/get ; availability QUERY
  alt dates free & instant_book
    BW->>PS: availability RESERVE (PK on property,night)
    PS-->>BW: 200 reserved / 409 DATES_UNAVAILABLE
  end
  BW->>BD: TXN: insert reservation + history + processed_events + outbox
  BW->>K: (relay) booking.pending | booking.approved | booking.rejected
  BW->>K: commit offset (after DB commit)
  K->>GW: booking.* (broadcast group)
  GW-->>UI: WebSocket booking.status
```

Host approval: `POST /bookings/approve` → RESERVE (409 ⇒ reservation auto-DECLINED) → TXN: `CONFIRMED` + history + auto-decline overlapping PENDING + outbox → 200; events flow as above.

## 5. AI debate flow (Core #3, #5, 7)

```mermaid
sequenceDiagram
  autonumber
  participant UI as UI (WS)
  participant API as ai-api
  participant K as Kafka (key=trace_id)
  participant P as parser
  participant A as matcher · risk · value
  participant C as chair
  participant U as auditor
  participant E as explainer
  UI->>API: POST /ai/requests
  API->>K: ai.requests.created
  K->>P: parse (LLM+rules) + pool snapshot
  P->>K: ai.requests.parsed (pool_id)
  K->>C: created → plan (plan_id); parsed → open Round 0 (deadline 15 s)
  K->>A: parsed → each ranks independently (no access to debate.round.0)
  A->>K: debate.round.0.opinion ×3
  K->>C: opinions → disagreement metric
  C->>K: debate.round.1.challenge (disagreement challenges + ALWAYS one to auditor)
  K->>A: challenges for matcher/risk/value
  K->>U: audit challenge
  A->>K: debate.round.2.response + vote
  U->>K: debate.round.2.response + vote
  K->>C: collect (deadline 10 s; missing ⇒ ABSTAIN+limitation)
  C->>C: tally; rule if no majority; re-check availability (tool call)
  C->>K: ai.results.final (dissent, risks, confidence)
  K->>E: final → explanation
  E->>K: ai.results.explained
  K-->>UI: every message streamed over WebSocket (replay on reconnect)
  UI->>API: POST /ai/tasks/{id}/approve|reject
  API->>K: ai.results.approval
```

Everything on the stream is persisted by `ai-recorder` into `debate_messages` — the debate can be replayed from storage alone (R-7.13, 13.5).

### 5.1 Harness (control layer) — one shared library `ai-service/harness`, used by every agent process and the chair

| Harness duty (R-7.5.1) | Mechanism |
|---|---|
| Workflow state | `ai_tasks.state` ∈ `WAITING → PLANNING → IN_DEBATE → AWAITING_APPROVAL → COMPLETED`, plus `FAILED`, `TIMED_OUT`; each transition appended to `state_history` with reason |
| Message routing / isolation | Key = `trace_id`; every handler loads `ai_tasks[trace_id]` and **drops messages for unknown or closed traces** (logged); per-trace state objects only |
| Input/output checks | Output schema validation (Pydantic) **plus** semantic checks: every `property_id` ∈ pool snapshot, scores ∈ [0,1], ranking sorted, `trace_id` equals the task's, reasons non-empty. Violation ⇒ message rejected, `step_log` error, chair sees a missing/invalid agent |
| Reliability | Deadlines per round, shared retry/DLQ/idempotency code |
| Safety / permissions | `ActionGuard`: an allow-list of tools per agent (read pool, read features, publish own topic). Actions `confirm_booking`, `change_availability`, `send_message` are **not in any allow-list**; attempting one raises `ActionNotPermitted`, is logged, and the output is rejected. The only path to a booking from an AI result is a human approval row (`ai_approvals`) |
| Observability | Plan, tool calls, messages, reflection notes, errors written to Mongo; `step_log` with latency |

**Plan (human-readable, R-7.5.2)** created by the chair on `ai.requests.created` and stored in `ai_plans` (`plan_id` ↔ `trace_id`):

| # | Step | Agent | Input | Expected output | Depends on |
|---|---|---|---|---|---|
| 1 | Read dates & requirements | parser | request text | structured requirements | — |
| 2 | Retrieve available properties (pool snapshot) | parser (tool call) | requirements | `pool_id`, ≥1 property | 1 |
| 3 | Independent rankings | matcher, risk, value | pool | 3 opinions (≥2 required) | 2 |
| 4 | Identify disagreements | chair | opinions | disagreement score, challenge list | 3 |
| 5 | Challenges and responses/votes | chair + agents + auditor | challenges | votes, responses | 4 |
| 6 | Verify availability again | chair (tool call) | top choice | `availability_verified_at` | 5 |
| 7 | Prepare recommendation for human approval | chair, explainer | tally | `ai.results.final` + explanation | 6 |

Each step has `status` ∈ `PENDING|RUNNING|DONE|SKIPPED|FAILED`; the chair starts step *n* only when its dependencies are `DONE`; changes (e.g. step 3 completed with 2 of 3 agents) are appended to `plan.changes[]` so the final trace shows the original plan plus modifications.

### 5.2 Deterministic scoring, disagreement, votes, decision rule (summary; ADR-009 holds the detail, M4/M5 finalise constants in S13/S14)

- **Pool and eligibility:** the parser search applies city, date availability, `capacity ≥ guests`, and `status=ACTIVE`; it caps the pool at 40. Matcher and value also enforce requested property types and minimum ratings. **Since 2026-11-30 the parser also sends the guest's stated budget (`max_price`), required amenities (all of them) and minimum rating to the search, so a listing over budget or missing a required amenity never enters the pool** (ADR-009, "Pool constraints"). Price and amenity fit remain score inputs among the listings that pass, and rating is scored above any stated minimum. A request whose limits no listing meets ends in `NO_MATCH` with a warning that names the limits.
- **matcher-v1:** `price_fit = min(1, budget / nightly_price)` when a budget is supplied, otherwise `minimum eligible pool nightly price / nightly_price`; `amenity_fit = matched required amenities / required amenities` (1 when none are required); `rating_fit = rating / 5`. `score = 0.35 * price_fit + 0.40 * amenity_fit + 0.25 * rating_fit`.
- **risk-v1:** `safety = 1 − (0.30·host_cancel_rate + 0.25·cleanliness_complaints_norm + 0.15·missing_amenity_norm + 0.15·price_anomaly + 0.15·unresponsive_host)`; ranks by `0.7·safety + 0.3·constraint_fit`; flags properties with `safety < 0.5` as HIGH risk.
- **value-v1:** `rating_norm = rating / 5`; `price_norm = nightly_price / minimum eligible pool nightly price`; `amenity_extras_norm = count(amenities not requested) / maximum such count in the eligible pool` (0 when all counts are zero); `review_confidence = review_count / (review_count + 5)`. `score = 0.5 * (rating_norm / price_norm) + 0.3 * amenity_extras_norm + 0.2 * review_confidence`.
- **US-26 opinion output:** factor values are the weighted contributions, rounded to six decimal places, and must sum to the score. Results sort by descending score and then ascending `property_id`; at most ten are returned. Confidence equals the top score and is not a calibrated probability. An empty eligible pool emits no opinion.
- **Round 0 isolation:** matcher and value use separate consumer groups. They subscribe to `ai.requests` and `debate.round.1`, not `debate.round.0`; their initial opinions read only the parsed request and the pool snapshot.
- **Disagreement score** = `1 − mean pairwise Jaccard(top-3 sets)`; a challenge is **required** if any two `top1` differ or score ≥ 0.34. The auditor is **always** challenged.
- **Votes:** deterministic functions of the stored challenge evidence (e.g. SWITCH only if the challenger's evidence shows the leader's `safety < 0.5` and the alternative's own score ≥ 0.8× the agent's best; ABSTAIN if confidence < 0.4 or evidence missing). Same stored messages ⇒ same decision (reproducible, 13.5).
- **Decision rule:** consensus if one property has > 50 % of non-abstaining votes. Otherwise (**written rule**): among properties within 0.05 of the top consolidated score, exclude `safety < 0.5`, pick highest `safety`, then lowest price — outcome `RESOLVED_BY_RULE` or `DEADLOCK_FORCED` when tied on safety. Rationale: availability and safety outweigh small price differences. **When the risk agent is missing** (timeout or invalid output, US-39) there is no safety score: the rule then picks the lowest price among the candidates within 0.05 of the top, the outcome is `PARTIAL`, and `limitations` says safety was not assessed and the guest should check the host and the listing.
- **Reflection (≤ 1 cycle):** constraint / evidence / risk / conflict / action checks run by each agent on its own output; may `REVISE` (drop violating items) once; note stored in the opinion.
- **Timeouts (assumption G9):** parser step 20 s (LLM falls back to rules after 8 s); Round 0 deadline 15 s, quorum ≥ 2 of 3; challenge `respond_by` 10 s; missing vote = `ABSTAIN(TIMEOUT)` and listed in `missing_agents`; whole task 60 s ⇒ `TIMED_OUT`. Late messages are stored but ignored (flagged `late:true`).
- **Versioning (R-7.5.4):** agent weights live in `agent_versions` (e.g. `matcher-v1`, `matcher-v2`); active version pointer changed only by a human `promote`; old versions retained for rollback; each run records the version it used.

## 6. Kafka topology

See [kafka-event-contracts.md 2 and 8](kafka-event-contracts.md). Summary: 3-partition topics keyed by `property_id` (domain) or `trace_id` (AI) — ADR-005 — each with a 1-partition `.dlq`; `booking-worker` scalable 1→3 instances (R-9.4); broadcast groups (`realtime-gw-*`, `ai-ws-*`) use one group id per instance.

## 7. Data ownership

```
 user-service ─────────► MySQL user_db        (guests, hosts, credentials)
 user-worker  ─────────► MySQL user_db        (counters only)
 property-service/worker ► MySQL property_db  (properties, amenities, saved, availability_blocks, calendar_nights, outbox)
 booking-service/worker ─► MySQL booking_db   (reservations, status_history, ai_approvals, waitlist, outbox)
 messaging-service ─────► Mongo threads, messages
 review-service/worker ─► Mongo reviews, reservation_facts
 analytics-logger/service► Mongo event_log, property_features ;  every service ► Mongo step_log (append-only, write-only)
 ai-api / agents / recorder ► Mongo ai_tasks, ai_plans, property_pools, debate_messages, approvals, feedback, agent_versions, eval_*
 property-service ─────► Redis search:*, availability cache, presence:*
```
**Rule:** a service writes only its own stores. Reads of another service's data go through its REST API or a local replica built from events — the **only** exceptions are documented: the append-only `step_log` (ADR-013) and the agents' read-only access to `property_features` and pool snapshots.

## 8. Redis design (Core #4)

| Key | Content | TTL |
|---|---|---|
| `search:ns:{city}` and `search:ns:global` | integer namespace version (bumped by `INCR` on any listing/availability change in that city) | none |
| `search:{city}:{ns}:{sha1(normalised filters)}` | JSON result page | 60 s |
| `presence:{property_id}` (E3) | sorted set of `session_id → last_heartbeat` | members expire after 45 s |

Reads: get namespace → build key → `GET`; miss ⇒ MySQL ⇒ `SETEX`. Writes: after the MySQL commit, `INCR` the namespace(s) (O(1), makes every old key for that city unreachable) and publish `property.updated` through the outbox; the invalidator consumer repeats the `INCR` as a safety net. Redis calls use a 50 ms timeout and a circuit breaker; any error ⇒ MySQL path (`meta.cache:"BYPASS"`). ADR-006 explains why this also defeats the "read old value, repopulate after invalidation" race.

## 9. Deployment architecture (local, Docker Compose) — R-2.B

| Group | Containers |
|---|---|
| Infra | `mysql` (8.0, volume), `mongo` (7, volume), `redis` (7), `kafka` (KRaft single node, volume), `kafka-ui` (dev tool to show raw records/offsets for evidence — optional) |
| APIs | `user-service`, `property-service`, `booking-service`, `messaging-service`, `review-service`, `analytics-service`, `ai-api`, `realtime-gateway` |
| Workers | `user-worker`, `property-worker`, `booking-worker` (scalable), `waitlist-worker`, `review-worker`, `analytics-logger` |
| Agents | `agent-parser`, `agent-matcher`, `agent-risk`, `agent-value`, `agent-auditor`, `agent-chair`, `agent-explainer`, `ai-recorder` (one image, different command) |
| Client | `frontend` (Vite dev server on host during development; Nginx container for the demo build) |
| Host (not in Docker) | **Ollama** (`qwen3:8b`) — containers reach it at `http://host.docker.internal:11434` because Docker on macOS cannot use the Apple GPU |

Footprint: **measured for the four infrastructure containers (S0, idle after the smoke test): MySQL ≈ 374 MiB, MongoDB ≈ 158 MiB, Redis ≈ 6 MiB, Kafka ≈ 536 MiB — ≈ 1.1 GiB total** (`docs/evidence/S0/docker-stats-*.txt`). The ~25 Python service containers are still an estimate (≈ 3–4 GB) until they exist; Docker Desktop must be set to 16 GB. Every container has a health check; `docker compose up` starts in dependency order (`depends_on: condition: service_healthy`). Secrets/passwords come from `.env` (git-ignored; `.env.example` committed).

**Local Kafka vs Confluent Cloud:** local = free, no credentials, reproducible by the grader, full admin access for offsets/lag; Confluent Cloud = managed, real network latency, needs an account/keys/cost control. Not needed for any requirement ⇒ deferred (ADR-002).

### 9.1 Repository layout (adapted from your Stage 8 sketch to one-language backend)

```
airbnb-distributed-platform/
├── frontend/                      # React + TS + Tailwind (Vite)
├── services/
│   ├── user-service/  property-service/  booking-service/  messaging-service/
│   ├── review-service/ analytics-service/ realtime-gateway/
│   └── ai-service/                # ai-api, agents/, harness/, evaluation/
├── workers/                       # thin entry points: booking_worker.py, property_worker.py, …
├── shared/
│   ├── event-contracts/           # envelope schema, payload schemas, validator, topics.yaml, samples, tests
│   ├── api-contract/              # common Pydantic models, error codes, endpoints.yaml
│   └── platform/                  # kafka client wrapper, retry/DLQ, outbox, idempotency, logging, auth (JWT), step_log
├── databases/{mysql,mongodb}/     # V00N__*.sql, 001_init.js, seed generators
├── infrastructure/{docker,kafka}/ # compose helpers (topics are created by scripts/create_topics.py from shared/event-contracts/topics.yaml)
├── tests/{integration,concurrency,performance,failure-recovery}/
├── evaluation/                    # 50 requests, 200-property pool, labels, runners
├── docs/  scripts/  .github/workflows/  docker-compose.yml  CLAUDE.md  README.md
```
Each service follows `app/{api,domain,repository,models,events}` — **model + data-access layer** separated from route handlers (R-3.4).

## 10. Cross-cutting concerns

| Concern | Design |
|---|---|
| Observability | `trace_id` on every log line/event; `step_log` per important step; `event_log` per Kafka message; `/analytics/trace/{trace_id}`; Kafka UI for raw records |
| Security (lean) | JWT roles; ownership checks in services; service tokens for internal calls; CORS limited to the UI origin; no secrets in git |
| Config | environment variables only; business constants (cancellation window, timeouts, weights) in one `config`/`rules` module per service |
| Testing | unit (logic, validation, scoring, envelope), integration (real MySQL/Mongo/Redis/Kafka via Compose), distributed (concurrency, restart, duplicates, malformed, outage, timeout, 3-debates), performance (Apache JMeter). Every distributed test = one script under `tests/…` that prints evidence to `docs/evidence/` |
| Performance knobs | partitions=3; booking-worker instances 1 vs 3; Redis on/off; indexes on/off; documented in the performance report |

## 11. Integration milestones

| Day | Milestone | Needs |
|---|---|---|
| 2 | **S0:** compose up; envelope validator; produce→consume→DLQ demo; MySQL/Mongo scripts run clean | everyone |
| 4 | Seed data + property search API stub + availability contract stub (so booking and AI can develop in parallel) | M2, M4 |
| 8 | **M1:** search → request → worker → pending → host approve → live status in UI | M1–M3 + frontend |
| 10 | Debate end-to-end in UI with human approval | M4, M5 |
| 11 | Dashboards on real data; benchmark and perf runs | all |
| 12 | Feature freeze, evidence complete | all |
