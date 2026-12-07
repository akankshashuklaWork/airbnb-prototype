# Airbnb Prototype: project report

SJSU Distributed Systems, group project. Educational prototype; not affiliated with Airbnb, Inc. Team of five (P1 to P5); who
owned each slice is in [`docs/contributions.md`](contributions.md).

**Repository:** <https://github.com/akankshashuklaWork/airbnb-prototype>

Written 2026-12-07 from the repository on `main` (updated the same day after PRs #232 and #234 to #237 were merged). Every number
below links to the evidence file it comes from; a claim without a file is marked as not verified. PDF version:
[`docs/project-report.pdf`](project-report.pdf).

## 1. Summary

We built a vacation-rental marketplace as a set of independent services that talk through REST for requests that need an answer
now and through Kafka for everything else: booking requests, availability changes, reviews, messaging events, analytics and a
seven-agent AI debate that recommends a stay. MySQL holds the transactional data (users, listings, availability, reservations),
MongoDB the document data (messages, reviews, event and step logs, AI tasks and debate messages), Redis the search cache and
presence. A React client covers the guest and host journeys and four dashboards.

What the evidence shows:

- **Double booking is impossible at the database.** 50 guests racing for the same nights: exactly 1 succeeds and 49 get 409, on a
  real MySQL and again over HTTP on the AWS deployment.
- **Kafka consumers are safe to retry and restart.** A duplicate delivery makes one reservation; malformed messages go to the
  dead-letter topic; after a SIGKILL of the worker, 120 of 120 requests became exactly 120 reservations.
- **The cache is the single largest performance win:** 12 to 23 times the search throughput on 20,000 listings.
- **The AI debate is safe and explainable but not more accurate than a simple baseline** on our 50-request benchmark (precision@10
  0.540 against 0.578). We report this rather than hide it, with the diagnosis.
- **The AI intake path went from about 0 to 7.8 requests per second** on AWS (100 users) once a cache miss stopped holding up
  the cache hits queued behind it and the model was told not to "think" before answering.
- **The system runs on AWS EKS**, and the benchmark reproduced there exactly (all 600 rankings identical to the laptop run).

## 2. What was built

| For | Features |
|---|---|
| Guests | sign-up and profile, search with filters (city, dates, guests, price, type, amenities, rating), saved stays, booking request, cancellation, messaging, reviews, trips and activity dashboard, AI assistant |
| Hosts | listings, availability (block and unblock), approve or decline requests, messaging, portfolio dashboard (occupancy, price, revenue, funnel, ratings, response time) |
| AI assistant | natural-language request, live debate view (opinions, challenges, votes, dissent), recommendation with reasons and risks, "why not another property?", approve, edit or reject; only an approval can lead to a booking |
| Operators | platform, AI-debate and trace-explorer dashboards from real database records, Kafka events and stored debates |
| Extensions | waitlist with FIFO offers (E1), presence counter (E3); see [`docs/extensions-proposal.md`](extensions-proposal.md) |

The API (40 endpoints and the WebSocket) is in [`docs/api-specification.md`](api-specification.md); professor endpoint names are kept
verbatim. Event contracts: [`docs/kafka-event-contracts.md`](kafka-event-contracts.md) and `shared/event-contracts/`. Database
design: [`docs/database-design.md`](database-design.md).

## 3. Architecture

Full design: [`docs/architecture.md`](architecture.md) (service catalogue, flows, topology) and
[`docs/architecture-decisions.md`](architecture-decisions.md) (ADR-001 to ADR-016, each with the rejected alternative).

**Services.** One backend language (Python 3.12, FastAPI; ADR-001). Eight APIs (user, property, booking, messaging, review,
analytics, AI, realtime gateway) and about twenty workers and agent processes, each its own process (or Kubernetes Deployment),
all built from one shared library for the envelope, validation, retry, dead-letter publishing, outbox and step logging.

**Synchronous or asynchronous** (architecture section 3):

| Interaction | Style | Why |
|---|---|---|
| Browse, search, profile, message lists | REST | the user needs the answer now |
| Booking request | REST 202, then Kafka, then the booking worker | absorbs bursts, serialises per property, retry and DLQ |
| Host approve, decline, cancel | REST in one database transaction, event through the outbox | the host needs a definite answer; the database is the guard |
| Status to the browser | Kafka, then the realtime gateway, then WebSocket | live updates without polling |
| Counters, ratings, cache invalidation, analytics, waitlist | Kafka consumers | not on the user's critical path |
| AI debate | Kafka only between agents | no agent-to-agent HTTP (enforced by a test that fails on any such call) |

**Kafka.** Apache Kafka 3.8 in KRaft mode, one broker, 3 partitions per topic, topic auto-creation off so a typo fails loudly
(ADR-002). 21 topics, each with a dead-letter topic (42 in all), listed in `shared/event-contracts/topics.yaml`. Every message uses
one envelope (event id, type, entity, trace id, idempotency key, payload) validated before publish and after consume. Partition
keys keep one property's or one AI task's events in order (ADR-005).

**Data ownership.** Each service owns its database: MySQL `user_db`, `property_db`, `booking_db` (separate users with only the
grants they need); MongoDB collections per service; Redis for search cache keys and presence (ADR-007).

## 4. The distributed-systems problems and how they were solved

| Problem | Solution | Evidence |
|---|---|---|
| Two guests book the same nights (core 1) | an availability ledger in MySQL: one row per held night with primary key (property, night), so the database itself refuses the second holder; versioned updates for hosts (ADR-003) | 50-way race: 1 win, 49 conflicts; 7 race tests on real MySQL ([`docs/evidence/S5/`](evidence/S5/)); the same over HTTP on AWS ([`docs/evidence/S5/availability-eks-20261207/`](evidence/S5/availability-eks-20261207/)) |
| A consumer crashes, retries or receives a duplicate (core 2) | idempotent consumers (a `processed_events` table per database), offsets committed only after the work, bounded retry then dead-letter, transactional outbox for state changes (ADR-004, ADR-014) | five reliability tests ([`docs/evidence/S9/`](evidence/S9/)); recovery after SIGKILL: 120 of 120, recovery 16.5 to 17.1 s ([`docs/evidence/S9/recovery-measurement-20261206/`](evidence/S9/recovery-measurement-20261206/)) |
| Concurrent AI debates must not mix (core 3) | every event carries the task's trace id; the task id is the partition key; agents check that every output names only their task's pool | three concurrent debates and a 51-debate replay audit ([`docs/evidence/S14/us31/`](evidence/S14/us31/)) |
| The search cache must not serve stale results (core 4) | cache-aside with a per-city namespace version; a listing or availability change bumps the version, and a Kafka consumer does the same as a safety net (ADR-006) | [`docs/evidence/S4/`](evidence/S4/), invalidation latency in [`docs/evidence/perf/`](evidence/perf/) |
| Agents disagree or deadlock (core 5) | a written debate protocol: independent round 0, chair challenges on disagreement, votes, a deterministic decision rule, DEADLOCK_FORCED with a dissent note (ADR-009) | [`docs/qualitative-cases.md`](qualitative-cases.md) case 7 |

## 5. The AI multi-agent system

Seven agents, each a Kafka consumer: **parser** (request to requirements; Qwen `qwen3:8b` via Ollama with a deterministic rule
fallback and a semantic cache; with `SEMANTIC_MISS=rules` a cache miss gets the rules answer at once while the model fills the
cache in the background; default `wait`), **matcher**, **value** and **risk** (independent round 0 rankings), **fairness auditor** (always challenged; checks
whether an unrequested factor decided the result), **chair** (plan, deadlines, disagreement, challenges, votes, decision rule,
availability re-check) and **explainer** (plain-language explanation; template fallback). Scoring is deterministic; the language
model is used only at the edges, for parsing and explaining (ADR-008), so every decision can be replayed.

Safety: an ActionGuard limits each agent to the topics it may publish; outputs are validated (wrong task, property outside the
pool, missing evidence are rejected and logged); a watchdog times out stuck tasks; nothing books without a human approval
(ADR-010). Fault injection (an invalid or a delayed agent) shows the debate continuing safely
([`docs/evidence/S16/us39/`](evidence/S16/us39/)).

Self-improvement: the matcher and value agents read an active weight version from a registry on every request; a reviewer
promotes or rolls back a version without a restart, and each opinion records the version it used
([`docs/evidence/S16/b1/`](evidence/S16/b1/)). Reflection: the matcher and risk agents run five checks on their own ranking and may
revise once ([`docs/evidence/S16/reflection-live-case-20261206/`](evidence/S16/reflection-live-case-20261206/)).

## 6. AI evaluation

**Benchmark.** 50 natural-language requests in five categories over a fixed 200-property pool; two independent human label
passes and an adjudication, committed before any system run ([`evaluation/labels/`](../evaluation/labels/)). Results
([`docs/evidence/S16/benchmark-independent-labels-20261206/`](evidence/S16/benchmark-independent-labels-20261206/)):

| Configuration | Precision@10 | Recall@10 | Mean rank of the top choice | Top choice missed |
|---|---:|---:|---:|---:|
| Human "ceiling" | 0.449 | 0.754 | 52.18 | 25% |
| Filter-count baseline (no model) | 0.578 | 0.932 | 10.2 | 4% |
| Single-agent matching | 0.580 | 0.934 | 14.06 | 6% |
| Full debate without the auditor | 0.540 | 0.889 | 11.7 | 4% |
| Full debate with the auditor | 0.540 | 0.889 | 11.7 | 4% |

**The debate does not beat the baseline.** Precision is lower in 9 requests, higher in 1, equal in 40. Diagnosis from the stored
messages: the chair's consolidation counts a property an agent did not list as 0, so a property ranked first by one agent but
missing from another's top ten loses to one all three list; and 7 of the 8 wrong recommendations are "outdoors" requests whose key
requirement (trail access) the parser does not extract and the database has no column for. The "ceiling" is not an upper bound:
the labels follow the stated limits, which the filtered pool already enforces. All three runs were repeated on the AWS deployment
on 2026-12-07 with identical results ([`docs/evidence/S16/benchmark-eks-20261207/`](evidence/S16/benchmark-eks-20261207/)).

**Human approval study** ([`docs/evidence/S15/d9-approval-study-20261205/`](evidence/S15/d9-approval-study-20261205/)): 35
recommendations decided in the app by one reviewer: 23 approved as is (66%), 5 edited (14%), 7 rejected (20%), every rejection
with a category and a written reason. All 35 met city, guests, budget and amenities; most rejections and edits trace to the risk
agent's "not enough history" note on seeded listings.

**Qualitative cases** ([`docs/qualitative-cases.md`](qualitative-cases.md)): three wrong recommendations traced through the round
messages, three cases where the auditor changed the outcome (one found in stored debates, two constructed), one forced deadlock.
Re-run on AWS: [`docs/evidence/S16/qualitative-eks-20261207/`](evidence/S16/qualitative-eks-20261207/).

**Reflection and versions.** Over the 50 requests, reflection on against off changed no recommendation (both agents answered
KEEP in all 50); in one constructed live case it removed two wrong-type listings and the wrong-type runner-up. A candidate weight
version (value-v2) changed 3 recommendations and no aggregate metric. Re-run on AWS:
[`docs/evidence/S16/reflection-eks-20261207/`](evidence/S16/reflection-eks-20261207/).

## 7. Performance

All runs and settings: [`docs/performance-report.md`](performance-report.md), raw files in [`docs/evidence/perf/`](evidence/perf/).
JMeter 5.6.3 is the load tool. Runs were on one laptop that also ran every service and database, so read them as comparisons;
the AI intake comparison was repeated on AWS EKS (below).

| What | Result |
|---|---|
| Search, 20,000 listings, JMeter, 1 to 100 users | Redis cache: 172 to 291 requests/s against 7.5 to 22.9 uncached; p95 at 100 users 425 ms against 8,276 ms |
| Database indexes | help one selective query shape (city, price, type: 4 to 9 times faster); neutral or slower for the others, explained from the query plans |
| Booking request through Kafka | the API accepts up to 55/s, the worker writes 5 to 10/s; every accepted request became a reservation; below the worker's capacity a request is a row in about 0.17 s (p50) |
| Kafka consumer scaling | 3 consumers in one group drained a 3-partition topic about 3.5 times faster than one (median of 5 rounds, noisy) |
| Failure recovery | retry 1.54 s over 3 attempts then dead-letter; after SIGKILL 120 of 120 processed exactly once, recovery 16.5 to 17.1 s |
| AI stream to the browser | publish to browser p50 270 ms, p95 486 ms (100 messages) |
| AI intake, four configurations (100 users, laptop, 2026-11-30) | B 0.06/s, B+S (semantic cache) 0.31/s, B+S+K (3 parser consumers) 0.34/s, B+S+K+Other (3 recorder consumers) 0.20/s |

The semantic cache gave 5 times the AI intake throughput; the next two steps did not add to it. Diagnosis
([`docs/evidence/perf/diagnosis-20261130/`](evidence/perf/diagnosis-20261130/)): the recorder's lag was always 0, so more recorders
could not help; the limit is the parser, where a cache miss waits up to 150 s for the CPU-only model and holds the cache hits
queued behind it on the same partition.

**The fix, measured on AWS EKS** ([`docs/evidence/perf/four-configs-eks-20261207/`](evidence/perf/four-configs-eks-20261207/),
2026-12-07). Two changes to the parser: a cache miss is answered by the rules at once while the model fills the cache in the
background, and the model is asked not to think before its JSON answer (one parse: 87.8 s and 885 tokens with thinking, 9.9 s and
91 tokens without). Each configuration ran with the old and the new parser, 100 users, 300 s, in a separate benchmark namespace
with Ollama alone on a 16-vCPU node; JMeter ran in a pod inside the cluster. Successes per second:

| Configuration | Old parser | New parser |
|---|---:|---:|
| B (no cache) | 0.007 | 0 |
| B+S (semantic cache) | 0.013 | 7.82 (p50 12.7 s, p95 17.0 s) |
| B+S+K (3 parser consumers) | 0 | 4.73 (292 failed) |
| B+S+K+Other (3 recorder consumers) | 0 | 7.87 (p50 10.8 s, p95 24.8 s) |

B stays at 0 because without a cache every request still waits for the model. With the parser no longer the limit, the next one
is the debate agents (one replica each), at about 8 per second: the 292 B+S+K failures are debates that missed their round-0
deadline. Three recorders made no difference, as on the laptop. One run per configuration, so no variance figure.

Caveat: the benchmark database had none of the MongoDB indexes the demo database has (`databases/mongodb/001_init.js` creates
them only in `rental_mongo`), so every AI task lookup scanned the collection and later runs got slower. With the indexes applied,
the same B+S (new parser) run gave 903 of 903 successful, 7.58 per second, p50 11.3 s, p95 24.8 s, against 185 successful and 188
failed (1.56 per second) without them (`index-check/` in the same folder). To repeat the run: `infrastructure/eks/bench/run.sh`
(see its [README](../infrastructure/eks/bench/README.md)).

## 8. Testing

| Kind | Size (counted on `main`) | Runs in |
|---|---|---|
| Python unit, service, integration, concurrency and failure-recovery tests | 1,194 test functions in 131 files | `make test`, `make test-services`, CI (lint, unit, and integration against real MySQL, MongoDB, Redis and Kafka) |
| Frontend component and accessibility tests | 40 files (Vitest) | CI |
| Browser end-to-end scripts | 23 (`frontend/e2e/`) | by hand against a running stack |
| Load tests | 3 JMeter plans plus measurement scripts (`tests/performance/`; `ai_intake_compare_k8s.py` for EKS) | by hand; results in `docs/evidence/perf/` |
| Reliability drills | 5 (outage, restart, duplicate, malformed, date conflict) | `make test-reliability` |

A feature counts as done only when its test ran and the raw output is saved under `docs/evidence/` (project rule).

## 9. Deployment

- **Local:** Docker Compose for MySQL, MongoDB, Redis and Kafka; services as processes (`make up`, `make topics`,
  `make services-up`). See the README.
- **AWS (EKS):** the same services on Amazon EKS in us-east-2 (Kubernetes 1.37, two t3.xlarge nodes), two images in Amazon ECR
  (one backend image for every Python process, one frontend), Kafka, MySQL and MongoDB as StatefulSets on EBS volumes, the website
  behind a load balancer restricted to known addresses. Versions, add-ons and container images are pinned, and a drift check
  (`infrastructure/eks/check.py`) compares the cluster with the files. Files: `infrastructure/eks/` (merged in PR #237);
  guide: [`docs/deployment-aws.md`](deployment-aws.md).
- **AWS benchmark namespace:** `airbnb-bench`, a copy of the deployment with its own Kafka, MySQL, MongoDB and Redis so load tests
  never touch the demo's data, plus a temporary 16-vCPU node for Ollama (`infrastructure/eks/bench/`).
- **Single EC2 instance:** an alternative one-machine deployment with nginx (`infrastructure/aws/`).

## 10. Submission checklist (brief section 12)

Status from [`docs/requirements-traceability.md`](requirements-traceability.md), recounted on `main` after the merges: 124 rows
done, 11 partly, 1 not started (the optional Travel Coach). One evidence path it links is missing (`docs/ai-evaluation.md`, see
item 8).

| # | Item | Status | Where |
|---|---|---|---|
| 1 | API design doc: endpoints, examples, errors, envelope | done | [`docs/api-specification.md`](api-specification.md) |
| 2 | Architecture diagram: client, services, topics, databases, workers, agents | done | [`docs/architecture.md`](architecture.md) |
| 3 | MySQL and MongoDB scripts, schema diagrams, indexes, samples | done | `databases/`, [`docs/database-design.md`](database-design.md) |
| 4 | Working guest and host journeys | done | `docs/evidence/S1` to `S11`, `docs/evidence/ui/` |
| 5 | Search, availability, booking, messaging, review, dashboards | done | `docs/evidence/S3` to `S12` |
| 6 | Topics, producers and consumers, groups, retries, idempotency, DLT | done | [`docs/kafka-event-contracts.md`](kafka-event-contracts.md), `docs/evidence/S9/` |
| 7 | Agent service, WebSocket, traces, rounds, votes, dissent, approval | done | `docs/evidence/S14/`, `S15/`, `S16/` |
| 8 | 50-request benchmark: two labels, adjudication, baseline, metrics, qualitative cases | mostly done | done: labels, adjudication, all five configurations, the three wrong cases. Partly: R-7.19 (the debate-versus-baseline diagnosis is written in the benchmark README and the qualitative cases, but the planned `docs/ai-evaluation.md` was never created), R-7.23 (one of the three auditor cases is from stored debates, two are constructed), R-7.24 (the live deadlock now stores DEADLOCK_FORCED: `docs/evidence/S16/b5/deadlock-run-after-fix-*.json`; the traceability row predates it) |
| 9 | Performance report with settings, graphs, comparisons | done | [`docs/performance-report.md`](performance-report.md); the AI intake fix measured on AWS in section 7 |
| 10 | Automated tests: service logic, envelope, idempotency, double booking, recovery | done | section 8 |
| 11 | Contributions page | done; each owner still confirms their rows | [`docs/contributions.md`](contributions.md) |
| 12 | Presentation and demo | partly | a deck exists outside the repository; the full recommended demo flow (R-11.1) has every step but has not been rehearsed end to end on record |

Also open: R-13.12 (live change request: the impact checklist is written, [`docs/change-impact.md`](change-impact.md); no drill has
been timed on record), R-13.13 and R-13.15 (second-person re-runs: several were repeated on the AWS deployment on 2026-12-07 by a
member who did not build them; the live failure and concurrency demo is still to do), R-1.4 (no recorded asset review).

## 11. Limitations

- **Accuracy:** the debate does not beat the baseline on this benchmark; the benchmark's requests are template-made, the labels
  were made by team members, and the outdoor-access requirement is invisible to the system.
- **Performance figures** come from one laptop that ran everything; run-to-run variation was up to 4 times. On AWS the AI
  intake reaches about 8 requests per second; past that the debate agents (one replica each) are the limit. The AWS
  four-configuration run had no MongoDB indexes in its benchmark database (section 7). The explainer still asks the model to think and
  times out under load, so it falls back to its template.
- **One Kafka broker** (replication factor 1): fine for a prototype, not for production. No payment flow (`payment.completed` not
  built).
- **Risk agent inputs** for seeded listings are synthetic, which cost trust in the approval study.
- **Security:** JWT authentication and per-service database users; no TLS inside the cluster (MySQL connections set
  `ssl_disabled`, PR #232), no rate limiting.

## 12. How to reproduce

The README's "Run it yourself" section starts the stack. Each evidence folder's README lists its exact commands. Key ones:
`make test`, `make test-reliability`, `python -m evaluation.runner` (benchmark scoring), `python -m app.harness.benchmark_run`
(benchmark runs, from `services/ai-service`), `tests/performance/cache_compare.py` and `ai_intake_compare.py` (JMeter runs),
`infrastructure/eks/deploy.sh` (AWS deployment), `infrastructure/eks/bench/run.sh check` then `run.sh demo` (the AI intake JMeter
run on AWS, about 7 minutes).
