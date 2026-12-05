# Architecture Decision Records (Design Pack — Stage 5)

**Status:** DRAFT v1 · Each ADR records: **Decision · Alternatives · Why · Trade-offs · Failure modes · Test · Evidence**. These are also your "defend it" cards (13.13: design + ≥1 rejected alternative + observed trade-off). **Every ADR marked *to measure* must get real numbers before the demo — do not quote numbers from this file.**

| ADR | Title | Core challenge / req |
|---|---|---|
| 001 | One backend language: Python + FastAPI; `confluent-kafka` client | P-1 |
| 002 | Local single-node Kafka (KRaft); 3 partitions; topic auto-create off | R-6.1, R-9.4 |
| 003 | Double-booking: DB-enforced night ledger + property-keyed ordering + reserve-then-confirm | **Core #1**, R-10.5 |
| 004 | Consumer reliability: manual commit after DB commit, idempotent write in same txn, transactional outbox | **Core #2**, R-6.15 |
| 005 | Partition keys and trace isolation | **Core #3**, R-13.11 |
| 006 | Redis cache-aside with namespace-version invalidation | **Core #4**, R-13.9 |
| 007 | Database assignment (what lives where) | R-3.3 |
| 008 | Deterministic agents, LLM only at the edges | R-7.14, 13.5/13.6 |
| 009 | Debate protocol: disagreement metric, votes, decision rule, deadlines | **Core #5**, 7.2 |
| 010 | Harness as a shared library + ActionGuard | R-7.32–7.37 |
| 011 | Auth: JWT roles + service tokens | G4 |
| 012 | Real-time: broadcast consumer groups → WebSocket gateway with replay | R-6.10, 13.4 |
| 013 | Observability: `event_log` via Kafka, `step_log` via direct write | R-8.5–8.7 |
| 014 | In-process bounded retry + DLQ (no retry topics) | R-10.3–10.4 |
| 015 | Approve/decline/cancel are synchronous; booking request is asynchronous | R-6.10 |
| 016 | Minor decisions (no API gateway, Kafka UI, JMeter (was Locust), migrations, IDs) | — |

---

## ADR-001 — One backend language: Python + FastAPI

- **Decision:** All services, workers and agents in Python 3.12 (FastAPI + Pydantic v2; SQLAlchemy Core or `aiomysql`/`pymysql`; `pymongo`/`motor`; `redis-py`; **`confluent-kafka`** client). Frontend React + TypeScript.
- **Alternatives:** Node/Express + TS for non-AI services (your original idea); mixed stack.
- **Why:** FastAPI is mandatory for the AI service. One language ⇒ one Kafka client, one validator (Pydantic) for envelopes and APIs, one test tool (pytest), shared `shared/platform` library, less setup for five beginners in 13 days.
- **Trade-offs:** lose Node's event-loop familiarity; Python needs care with blocking calls (run consumers in their own processes/threads, not inside request handlers).
- **Failure modes:** package wheels missing for the newest Python → pin **3.12**; `confluent-kafka` build issues on arm64 → S0 spike checks the wheel installs (**unverified until S0**).
- **Test:** S0 smoke test: produce → consume → DLQ with the shared client on every teammate's laptop.

## ADR-002 — Local single-node Kafka (KRaft), 3 partitions, auto-create off

- **Decision:** One Kafka broker in Docker (KRaft, no ZooKeeper); topics created by `scripts/create_topics.py` from `shared/event-contracts/topics.yaml` (3 partitions, replication 1, 7-day retention; DLQs 1 partition); `auto.create.topics.enable=false`.
- **Alternatives:** Confluent Cloud on AWS; 3-broker cluster; ZooKeeper mode.
- **Why:** Free, offline, reproducible by the grader, admin access for offsets/lag. 3 partitions are enough to show 1-vs-3 consumer scaling (R-9.4). Auto-create off means a typo in a topic name fails loudly instead of silently creating a new topic.
- **Trade-offs:** no replication ⇒ broker loss = data loss (acceptable for coursework; stated as a limitation); no network latency realism.
- **Failure modes:** broker restart — messages persist on a volume; clients reconnect (tested in S9 evidence).
- **Test/Evidence:** `kafka-topics --describe` output; consumer-group describe showing assignment across 1 vs 3 workers.

## ADR-003 — Double-booking prevention (Core #1)

- **Decision (three layers):**
  1. **Authoritative guard:** `calendar_nights` has `PRIMARY KEY (property_id, night)`. `RESERVE` inserts one row per night inside a transaction; any duplicate ⇒ rollback ⇒ 409. Host availability blocks use the same table, so a block can't overlap a reservation either.
  2. **Ordering:** `booking.requested` keyed by `property_id` ⇒ requests for the same property are processed sequentially per partition (fewer collisions, deterministic "first request wins").
  3. **Idempotent reserve-then-confirm:** booking-service calls `RESERVE` *first*, then commits `CONFIRMED` in its own DB. `RESERVE` is idempotent per `reservation_id` (unique `availability_blocks.reservation_id`).
- **Business rule:** many `PENDING` reservations may overlap; **only one can become `CONFIRMED`** (host approval or instant-book). When one is confirmed, overlapping `PENDING` ones are auto-`DECLINED` (`DATES_NO_LONGER_AVAILABLE`).
- **Alternatives rejected:**
  - *Optimistic `version` column only* — correct but produces retry storms under contention and doesn't cover two different tables (reservation vs block).
  - *App-level lock / in-memory mutex* — breaks with 2+ worker instances.
  - *Pessimistic `SELECT … FOR UPDATE` on a property row* — works, serialises more than needed, and is easy to get wrong (gap locks/deadlocks); the PK constraint gives the same guarantee with simpler code.
  - *Reservation holds with TTL* — extra state machine; a hold expiring *after* confirmation could re-open dates (worse failure direction).
  - *Kafka ordering alone* — fails once there are two producers/paths (approve REST + worker) or two partitions' worth of rebalancing.
  - *Single shared DB with ledger inside booking_db* — simpler transaction, but breaks service boundaries and the professor's `/properties/availability` ownership.
- **Trade-offs:** two-step cross-service flow (property then booking DB) — chosen order makes failures *fail safe*: worst case dates are temporarily unavailable, never double-booked. Cost: an extra REST hop inside the worker.
- **Failure modes:** crash analysis table in [database-design.md 5](database-design.md). A failed confirm commit KEEPS the hold so the retry can finish; the nights are freed only when the reservation can never be confirmed (cancelled or declined meanwhile). A hold nobody retries stays until the optional reaper: over-restrictive, never a double booking.
- **Test (`tests/concurrency/`):** (a) 50 concurrent `booking.requested` for the same instant-book property+dates from 50 guests ⇒ exactly **1** `CONFIRMED`, 49 `REJECTED`; (b) 10 concurrent `/bookings/approve` calls on 10 overlapping `PENDING` reservations ⇒ exactly 1 `CONFIRMED`; (c) SQL assertion: no two `CONFIRMED` reservations overlap (`SELECT … self-join` returns 0 rows); (d) same under 3 worker instances.
- **Evidence:** script output, DB dump of reservations/nights, trace IDs of winner and losers, Kafka offsets.

## ADR-004 — Consumer reliability (Core #2)

- **Decision:** `enable.auto.commit=false`. Handler order: validate → check `processed_events` → business write **and** `processed_events` insert **and** outbox insert in **one MySQL transaction** → commit offset. Events leaving the DB go through a **transactional outbox**; the relay publishes unpublished rows (at-least-once).
- **Alternatives:** auto-commit (loses messages on crash); exactly-once Kafka transactions (don't cover the MySQL write); commit-offset-then-process (at-most-once ⇒ loss); publish-then-write (phantom events).
- **Crash-point analysis (explain this to the professor):**

| Crash point | What Kafka has | What MySQL has | After restart |
|---|---|---|---|
| Before DB commit | offset **not** committed | nothing | message redelivered → processed normally |
| After DB commit, before offset commit | offset not committed | reservation + `processed_events` row | redelivered → `processed_events` hit → skip → commit offset (**no duplicate reservation**) |
| After offset commit | committed | everything | nothing to do |
| After commit, before outbox relay publishes | — | outbox row unpublished | relay publishes it later; consumers dedupe by `idempotency_key` |

- **Trade-offs:** outbox adds a table + relay loop (~½ day) and ≤ ~200 ms publish delay; duplicates are possible (handled by idempotent consumers).
- **Failure modes:** poison message ⇒ bounded retry ⇒ DLQ (ADR-014); relay crash ⇒ restarts, resumes from `published_at IS NULL`.
- **Test (`tests/failure-recovery/`):** publish N events; `docker stop booking-worker` mid-run (and a variant that kills after DB commit using a fault-injection flag); restart; assert reservation count = N, no duplicates, offsets advanced, `processed_events` rows present. Duplicate-event test: send the same envelope twice.
- **Evidence:** consumer group describe before/after (offsets & lag), retry log lines, `processed_events` rows, final DB state, DLQ count.

## ADR-005 — Partition keys and trace isolation (Core #3)

- **Decision:** Domain topics keyed by `property_id` (per-property ordering) — `message.sent` by `thread_id`. **All five AI topics keyed by `trace_id`.** Every AI handler (a) filters by `trace_id` against `ai_tasks`, (b) holds state per trace only (no globals), (c) ignores messages for unknown/closed traces. Idempotency keys include `task_id`/agent.
- **Alternatives:** topic per debate (topic explosion, slow create/delete); consumer group per debate (rebalance churn); single global chair state (cross-talk risk); key by agent (breaks per-trace ordering).
- **Why:** same key ⇒ same partition ⇒ ordered, co-located messages for one debate; different traces spread across partitions and run in parallel; trace checks make cross-contamination impossible even if keys collide on a partition.
- **Trade-offs:** hot partition if one trace is huge (not an issue at this size); 3 concurrent debates can share partitions — isolation depends on the `trace_id` filter, not on partition luck (explained explicitly).
- **Test:** start 3 debates simultaneously with different guests/properties/dates; assert for each `trace_id` in Mongo: all messages carry that `trace_id`; `pool_id` matches that request; the final recommendation ∈ that pool; no message from another trace appears in its chair state. Also a **negative test**: inject a message with mismatched `trace_id`/`task_id` ⇒ rejected + logged.

## ADR-006 — Redis cache-aside with namespace-version invalidation (Core #4)

- **Decision:** key = `search:{city}:{ns}:{hash(filters)}`, where `ns = GET search:ns:{city}`. On any listing/availability change after the MySQL commit: `INCR search:ns:{city}` and `INCR search:ns:global`. TTL 60 s as a last-resort bound. Redis calls have a 50 ms timeout; on any error go to MySQL.
- **Alternatives:** delete-by-pattern (`KEYS`/`SCAN` — O(N), blocks Redis); write-through (couples writes, complex for search results); TTL-only (stale reads up to TTL — violates "no stale data"); per-key delete (needs to know every filter combination that includes the property).
- **Why:** `INCR` is O(1) and makes all old entries unreachable at once. It also kills the classic race: a reader that started before the update computes from old data and writes under the **old** namespace, which nobody reads any more.
- **Trade-offs:** coarse invalidation (all searches in a city are invalidated when one listing changes) ⇒ lower hit ratio under heavy writes — *to measure* (hit ratio vs write rate is a good graph); orphaned keys wait for TTL.
- **Failure modes:** crash between MySQL commit and `INCR` ⇒ stale until TTL (≤60 s) — mitigated by the `property-cache-invalidator` consumer repeating the `INCR` from `property.updated`; Redis down ⇒ BYPASS (correct, slower). **Per process:** the breaker that skips the cache for one TTL after a failed `INCR` lives in one property-service process; with more than one process, the others keep serving from Redis until the invalidator above repeats the `INCR`, so part 2 is what closes that window (with a single instance, as in the demo, it does not apply).
- **Test:** miss → hit → update price → next search is MISS and shows the new price; concurrent update + read race test (100 iterations, assert never stale after update returns); Redis stopped ⇒ search still 200 with `BYPASS`.
- **Measure:** latency p50/p95/p99 cached vs uncached, hit ratio, invalidation cost (time of `INCR` + next-miss penalty), error rate with Redis down. JMeter plans in `tests/performance/jmeter/`.

## ADR-007 — Database assignment

See [database-design.md 1](database-design.md). Key points: availability ledger + reservations in MySQL (constraints/transactions); reviews, messages, traces, AI records in MongoDB (flexible, append-heavy); Redis only for disposable data. **Messages in Mongo** (not MySQL): conversation documents are append-only with no cross-row invariant. **One MySQL server, three schemas, three DB users** to save RAM while keeping logical ownership.

## ADR-008 — Deterministic agents, LLM only at the edges

- **Decision:** Parser and Explainer may call local Qwen; matcher, risk, value, auditor, chair (scoring, votes, tally, rules) are plain code with versioned weights.
- **Alternatives:** every agent LLM-driven (flexible but non-reproducible, slow, expensive; three concurrent debates would queue on one local model); fully rule-based including parsing (reproducible but weak NL understanding).
- **Why:** The benchmark must be reproducible; 13.5 requires the final resolution to be reproducible from stored messages; 13.6 requires separating measured evidence from generated explanation; baseline comparison (R-7.18) is meaningful only if agent behaviour is stable.
- **Trade-offs:** "agents" are less impressive than free-form LLM reasoning; mitigated by explicit reasons, evidence refs, and an LLM-written explanation that is *constrained to the evidence list*.
- **Failure modes:** LLM unavailable/slow ⇒ rule-based parser/template explainer fallback (recorded `method:"rules"/"template"`); LLM hallucinating a property or number ⇒ explainer output validator checks every property id and number against `evidence_facts`.
- **Test:** parser golden-file tests (20 sample requests, rules fallback must also pass); explainer validator test with a deliberately wrong output.

## ADR-009 — Debate protocol (Core #5, 7.2, 13.5)

- **Decision:** Rounds as in [architecture.md 5](architecture.md): R0 independent opinions -> consolidated mean ranking (an omitted candidate contributes zero) -> disagreement score (`1 - mean pairwise Jaccard` of top-3 sets) -> R1 sends one addressed challenge to each available R0 agent and always one audit challenge; agents whose `top1` differs from the consolidated leader explain their alternative, while agreeing agents defend the leader against the strongest available alternative -> R2 responses + votes (`KEEP/SWITCH/ABSTAIN` from deterministic rules over stored evidence) -> decision (majority of non-abstaining; else written rule: within 0.05 of top, exclude `safety < 0.5`, highest safety, then lowest price; **if the risk agent is missing, there is no safety score, so the rule shortlists the candidates within 0.05 of the top, takes the lowest price and says in `limitations` that safety was not assessed**) -> availability re-check -> `ai.results.final` with dissent.
- **Auditor v1:** insufficient-data signals used as negative evidence require abstention; a near-tied alternative (within 0.05 consolidated score) at least 0.2 safer than the leader is a supported switch finding. This is a deterministic subset, not the full fairness evaluation in US-35.
- **Timeouts:** R0 15 s (quorum ≥ 2 of 3), R2 10 s, task 60 s; missing agent ⇒ recorded in `missing_agents` and a `limitations` note; chair never waits indefinitely (deadline events persisted in `ai_tasks.deadlines`, re-armed on chair restart).
- **Alternatives:** unanimous-or-fail (deadlocks); chair picks by its own opinion (violates "chair coordinates only"); free-text LLM debate (non-reproducible).
- **Trade-offs:** deterministic votes can feel mechanical; the benefit is full reproducibility and honest dissent notes.
- **Failure modes:** all agents agree ⇒ no real debate; the mandatory auditor challenge still runs. Invalid output is rejected and treated as missing. The chair ignores messages with timestamps after the persisted deadline; recorder-side `late:true` annotation remains open under US-34.
- **Test:** deterministic unit tests cover disagreement, vote rules, deadline handling, partial results, and the written rule. The complete AI-service output is saved in `docs/evidence/S14/us28-ai-service-tests.txt`; MongoDB and Kafka integration, fault injection, and persisted-message replay remain unverified because the local stack was unavailable.
- **Pool constraints (2026-11-30):** the budget, required amenities and minimum rating a guest states are hard limits on the candidate pool. The parser sends them to `POST /properties/search` (`max_price`, `amenities`, `min_rating`; property-service applies price at most the maximum, all listed amenities, rating at least the minimum), and sends each one only when the guest stated it. Price and amenity fit stay score inputs among the listings that pass.
  - **Why:** the D9 approval study (`docs/evidence/S15/d9-approval-study/`) found recommendations that ignored the guest's budget and requested amenities, because the pool was filtered by city, dates and guests only; in the 19 rows checked before deciding, every rejection was an over-budget or missing-amenity listing. The live reflection check (`docs/evidence/S16/b2/`) did not fix this: the matcher dropped its over-budget choice, but the final recommendation was still over budget because the chair decides from all three opinions.
  - **Alternatives rejected:** keep price and amenities as soft scores only (the brief's own demo request says under $250 with parking and a kitchen); a chair veto on the final choice (more logic in the most sensitive agent, and a pool filter is checkable in one place).
  - **Trade-offs:** a request with limits no listing meets ends in `NO_MATCH` with a warning naming the limits, not a closest guess; the optional Travel Coach (nearby dates or prices) is not built. If the language model misreads a limit the pool can come back empty; the parser only accepts numbers and amenities the text supports.
  - **Test:** `services/ai-service/tests/test_parser.py` (search body, warning text) and the live check `python -m app.harness.pool_check`, saved in `docs/evidence/S13/pool-hard-constraints-live-*.txt` (real MySQL and property-service: of five listings, only the two inside the budget with both amenities reach the pool).

## ADR-010 — Harness as a shared library + ActionGuard

- **Decision:** One `harness` package wraps every agent consumer (validation, trace filter, idempotency, deadlines, reflection hook, persistence hooks, `ActionGuard` allow-list). Agents implement only `handle(message) -> output`.
- **Alternatives:** each agent re-implements checks (inconsistent); central orchestrator service calling agents (violates "no private calls", creates hidden coupling).
- **Why:** R-7.5.1 describes the harness as the *layer around* agents; one library makes it uniform and testable.
- **Trade-offs:** a bug in the library affects all agents ⇒ it gets the heaviest unit tests.
- **Test:** an agent that tries `confirm_booking` ⇒ `ActionNotPermitted`; invalid output rejected; reflection capped at 1 cycle; booking from an AI task without approval rejected by booking-worker (`INVALID_AI_APPROVAL`).

## ADR-011 — Authentication and authorization (assumption G4)

- **Decision:** `POST /auth/login` returns an HS256 JWT (`sub`, `role`, `exp`); services verify the signature with a shared secret from `.env`; ownership checks inside services (`NOT_OWNER` 403). Internal calls use `role=service` tokens. WebSockets take `?token=`.
- **Alternatives:** no auth (fails "unauthorized actions" tests); OAuth/OIDC (overkill); session cookies (cross-service awkward).
- **Trade-offs:** shared secret = anyone who has it can mint tokens (acceptable for coursework; stated as a limitation).
- **Test:** each endpoint: 401 without token, 403 with the wrong role/owner.

## ADR-012 — Real-time delivery

- **Decision:** `realtime-gateway` consumes status topics with a **unique consumer group per instance** (every instance sees every event) and pushes to subscribed WebSocket clients; AI debate stream is served by ai-api the same way and **replays stored messages on connect**. Each push carries `event_ts` and `server_ts` for latency measurement.
- **Alternatives:** polling (not real-time, can't meet 13.4 measurement); one shared group (each event reaches only one gateway instance ⇒ some clients miss it); Server-Sent Events (fine, but WS requested by the professor).
- **Trade-offs:** `auto.offset.reset=latest` for broadcast groups means missed events while disconnected ⇒ client refetches state via REST on reconnect (documented).
- **Test:** two browsers; Guest B books ⇒ Guest A's page shows dates unavailable without refresh; measure `event_ts → client receive` p50/p95 over 100 events (13.4, R-9.3).

## ADR-013 — Observability

- **Decision:** `event_log` = every Kafka message (written by `analytics-logger`, deduped by unique index). `step_log` = per-service steps with `latency_ms`, `status`, `error` written **directly to Mongo** (fire-and-forget) — a documented exception to "service writes only its own store".
- **Alternatives:** services publish logs to Kafka (`ops.log` topic) — pollutes "events by topic/throughput" metrics and adds load; ELK/Prometheus stack — too heavy for the schedule.
- **Trade-offs:** if Mongo is down, step logs are dropped (buffered briefly in memory) — acceptable; domain events still flow.
- **Test:** every workflow produces `step_log` rows with the same `trace_id`; `/analytics/trace/{id}` returns a merged timeline.

## ADR-014 — Bounded in-process retry + DLQ (no retry topics)

- **Decision:** transient errors: 3 attempts with 0.5/1/2 s backoff (+jitter) in the consumer; then DLQ. Permanent errors: DLQ immediately. DLQ record is a valid envelope (see Kafka contracts 6).
- **Alternatives:** retry topics with delays (`.retry.5s`, `.retry.30s`) — non-blocking, more topics/consumers; infinite retry — blocks the partition (head-of-line blocking).
- **Trade-offs:** in-process retry blocks that partition for up to ~3.5 s per failing message — acceptable at our volume; stated explicitly. A future improvement is retry topics.
- **Test:** poison message ⇒ exactly 3 attempts logged, then 1 DLQ record with original `trace_id` and reason; subsequent messages still processed.

## ADR-015 — Booking request async; approve/decline/cancel sync

- **Decision:** `/bookings/request` returns 202 and goes through Kafka (professor requires ≥1 async workflow and API/worker separation). Host decisions are synchronous with immediate 409s, committed in one DB transaction, events via outbox.
- **Alternatives:** everything async (host gets no immediate answer; more states); everything sync (no Kafka story, no burst absorption).
- **Trade-offs:** two code paths reach `CONFIRMED` (instant-book worker and host approve) — both call the same domain function and are covered by the same concurrency tests.

## ADR-016 — Minor decisions

| Topic | Decision | Reason |
|---|---|---|
| API gateway | none; UI calls services directly with CORS | One less moving part; not required |
| Kafka UI | optional dev container | Screenshots of raw records/offsets for evidence |
| Load tool | **Apache JMeter** (changed 2026-11-29; was Locust) | The team chose JMeter, which the brief names. JDK 21 and JMeter 5.6.3 are installed with Homebrew. The Locust runner was removed on 2026-12-04; JMeter is the only load tool. See `tests/performance/README.md` |
| IDs | `<prefix>-<uuid4>` strings | Matches professor's examples; no cross-service sequence |
| Migrations | numbered SQL + tiny runner | Fewer concepts than Alembic for beginners |
| Time | all UTC; DB `DATETIME(3)` | Consistent with envelope |
| Money | `DECIMAL(10,2)` in DB, 2-decimal numbers in JSON | No float drift in prices |
| Ollama | runs on the host, not in Docker | Apple GPU access |
