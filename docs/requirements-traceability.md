# Requirements Traceability Matrix (RTM) — Draft v0.1 (Stage 1)

**Source of truth:** `req_doc.docx` (professor's "Airbnb Style Rental and Booking Platform — Three Tier Architecture, Kafka and Agentic AI Services"). Every ID below is `R-<professor section>.<n>` so a reviewer can jump from an ID straight to the professor's section number. Stage 2 (SRS) will wrap these in final `REQ-*` IDs with measurable acceptance criteria; the `R-*` IDs stay as the "parent" reference.

**Design Pack link:** each `R-*` row is refined into `REQ-*` rows in [requirements.md](requirements.md) (Parent column). A `REQ-*` ↔ `R-*` coverage check script is a Day-3 action; until it runs, treat full coverage as **unverified**.

**Class legend**

| Code | Meaning |
|---|---|
| **M** | Mandatory — the document says "must / required / minimum", lists it in a checklist, or it is one of the five core features (13.14) |
| **T** | Team-selected — 13 feature that "may be assigned or implemented as extensions"; we must still *document* completed ones with evidence |
| **O** | Optional — document explicitly says optional |
| **X** | Team-original extension (13.14 "three original features") — mandatory to *propose*; content is ours |
| **P** | Proposed by us — NOT in the professor's document (our stack/tooling choices). Never counts as a requirement |

**Slice legend** (from the 16-slice order): S0 walking skeleton (added by us) · S1 profiles · S2 listings · S3 search · S4 Redis · S5 availability · S6 reservation request · S7 approve/decline/cancel · S8 double-booking · S9 consumer recovery · S10 messaging · S11 reviews · S12 analytics · S13 AI parse+match · S14 debate · S15 human approval+trace UI · S16 harness/reflection/improvement.

**Status legend:** ⬜ not started · 🟨 partly done or partly verified · ✅ done with linked evidence. **Refreshed 2026-11-30** (again after the benchmark re-run) from `docs/project-progress.md` and the files under `docs/evidence/` (read, not re-run, except the 50-request benchmark and the accessibility audit, which were run that day). Count: 113 ✅, 22 🟨, 1 ⬜ (R-7.7, the optional Travel Coach). The benchmark rows (R-7.16 to R-7.24) are 🟨 because the labels are not two independent human passes (see R-7.16). A ✅ means the evidence exists; it does not mean a second person has re-run it (R-13.15).

**Historical: what was proven at S0 (2026-11-12).** Kept as a record. Where a row below says "no real producers or consumers yet", it is out of date: the current status is in the tables that follow (R-6.8, R-6.14, R-6.15 and R-6.17 are now ✅ with S9 evidence).

| Row | Proof |
|---|---|
| R-3.3, R-3.7 | `docs/evidence/S0/databases-20261112T234446Z.txt` (scripts run from scratch on real MySQL 8 and MongoDB 7; 21 tables, 16 collections, 11 constraint violations rejected as designed); justification in `docs/database-design.md` section 1 |
| R-6.12 | `shared/event-contracts/envelope.schema.json` plus `tests/unit/test_envelope.py` |
| R-6.13 | `test_producer_rejects_invalid_envelope_and_sends_nothing` (before publishing) and the consume-side tests in `tests/unit/test_processor.py`; `docs/evidence/S0/smoke-20261112T234502Z.json` |
| R-6.8 🟨 | 21 topics and 21 DLQs created on a real broker; no real producers or consumers yet |
| R-6.14 🟨 | Three raw dead-letter records with original trace_id and failure reason in the smoke evidence; the booking consumer's DLQ proof (S9) is still to do |
| R-6.15 🟨 | Duplicate skipped in the smoke run; no real consumer yet |
| R-6.17 🟨 | Negative cases ran (smoke + unit tests); full negative-test logs come with S9 |

---

## 1 Overview & 2 Team and Deliverables

| ID | Sec | Requirement | Class | Stage | Slice | Evidence needed | St |
|---|---|---|---|---|---|---|---|
| R-1.1 | 1 | Genuine distributed, service-oriented system — not one app with unrelated endpoints | M | 5, 8, 12 | S0 | Independent service processes/containers; architecture diagram | ✅ Separate processes (`scripts/run_services.sh`, README process table); diagram in `docs/architecture.md` |
| R-1.2 | 1 | REST = synchronous client interface; Kafka = async domain events + multi-step workflows | M | 5, 7 | S0, S6 | Sequence diagrams; running flows | ✅ REST 202, then Kafka, then worker, then status: `docs/evidence/S6/us19-part2b-e2e-*` |
| R-1.3 | 1 | Agentic layer = services communicating through Kafka, no direct agent-to-agent HTTP | M | 5, 11 | S13–S14 | Code review + test proving no peer HTTP calls | ✅ Agents talk only through Kafka (`docs/evidence/S14/us31/`); `test_peer_opinion_data_does_not_change_an_agent_output` covers isolation; `services/ai-service/tests/test_no_agent_http.py` (38 tests) fails on any HTTP call in the agent and client code that is not a property-service or Ollama tool call, and pins which files may import an HTTP library: `docs/evidence/S14/no-agent-http-*.txt` |
| R-1.4 | 1 | Original educational implementation; no Airbnb branding | M | 4 | all | UI/asset review | 🟨 No Airbnb logo, brand assets or copy; disclaimer in the README; photos credited. No recorded asset review |
| R-2.1 | 2 | Team of up to 5; every member owns one vertical slice end to end and can explain an integration area | M | 3 | all | Contributions page | ✅ `docs/contributions.md` (owner and pull requests per slice); owners still to confirm their own rows |
| R-2.A | 2 | Deliverable A — API design doc: interfaces, requests, responses, errors, event contracts | M | 7 | — | `docs/api-specification.md` + OpenAPI | ✅ `docs/api-specification.md`: all 40 endpoints and the WebSocket (script-checked), `docs/evidence/api-contract/` |
| R-2.B | 2 | Deliverable B — working client, services, Kafka deployment, DBs, tests, deployment instructions | M | 8–12 | all | Repo + README + reproducible start | ✅ README quick start (`make up`, `make topics`, `make services-up`). Only the databases, Redis and Kafka run in Docker; the services are processes |
| R-2.C | 2 | Deliverable C — analytics dashboard from DB records and event logs | M | 14 | S12 | Dashboards on real data | ✅ Guest, host, platform and AI dashboards (`docs/evidence/S12/`). The host and guest activity pages were browser-checked with a mocked API, not against real services; AI precision and recall are empty until an evaluation run exists |
| R-2.D | 2 | Deliverable D — performance & scalability report with graphs and configuration comparisons | M | 13 | — | `docs/performance-report.md` | ✅ `docs/performance-report.md` with graphs and configuration comparisons; limits are stated in the report |
| R-2.E | 2 | Deliverable E — final presentation + demo (architecture, schema, analytics, AI workflow, performance) | M | 14 | — | Slides + demo checklist | 🟨 Deck drafted (6 slides) |

## 3 System requirements & 4 Entities

| ID | Sec | Requirement | Class | Stage | Slice | Evidence needed | St |
|---|---|---|---|---|---|---|---|
| R-3.1 | 3.1 | Tier 1: web UI (React or similar) supporting guest + host journeys | M | 4, 9 | all | Working UI | ✅ React app in `frontend/` (routes in `frontend/src/App.tsx`) |
| R-3.2 | 3.1 | Tier 2: REST/gRPC services + Kafka; each service has a clear interface and handles errors/failure states | M | 5, 7 | all | API doc; error-path tests | ✅ API document, route-conformance test, error-path tests per service (`docs/evidence/api-contract/`, `docs/evidence/ci/`) |
| R-3.3 | 3.1 | Tier 3: MySQL + MongoDB used appropriately with written justification | M | 6 | S0 | `docs/database-design.md` justification section | ✅ `docs/database-design.md` section 1; `docs/evidence/S0/databases-20261112T234446Z.txt` |
| R-3.4 | 3.1 | Each service has a model + data access layer; entities use the DAL for select/insert/update | M | 5, 9 | all | Code structure per service | ✅ Each service has `app/{api,domain,repository,models,events}` (`docs/architecture.md` 9.1) |
| R-3.5 | 3.1 | Async workflows: separate API service (accepts request, produces event) from worker (consumes event, updates DB) | M | 5, 9 | S6 | Separate processes; compose file | ✅ booking-service API and booking-worker are separate processes; same for property-relay and AI agents |
| R-3.6 | 3.2 | Appropriate column names, types, PKs, FKs, indexes, constraints | M | 6 | all | Schema + ER diagram | ✅ Keys, indexes and constraints exercised on real MySQL and MongoDB: `docs/evidence/S0/databases-20261112T234446Z.txt` (21 tables, 16 collections, 11 violations rejected) |
| R-3.7 | 3.2 | Scripts that create MySQL tables and MongoDB collections/indexes | M | 6 | S0 | `databases/mysql/*.sql`, `databases/mongodb/*.js` run from scratch | ✅ `databases/mysql/*.sql`, `databases/mongodb/*.js`: `docs/evidence/S0/databases-20261112T234446Z.txt` |
| R-3.8 | 3.2 | MySQL for strongly consistent data: users, listings, bookings, status transitions | M | 6 | S1,S2,S6 | Schema; transaction tests | ✅ MySQL tests: `docs/evidence/S1/us01-mysql-*`, `docs/evidence/S2/us11-part3-mysql-rerun-*`, `docs/evidence/S6/us19-part2a-mysql-*` |
| R-3.9 | 3.2 | MongoDB for reviews, event traces, AI reasoning, debate messages | M | 6 | S11,S14 | Collections; sample docs | ✅ Reviews (`docs/evidence/S11/`), event log (`docs/evidence/S12/us24-part1-*`), debate messages (`docs/evidence/S15/us33-part3-*`) |
| R-3.10 | 3.2 | Schema diagrams, sample documents, sample rows, DB-assignment justification | M | 6 | — | ER diagram + seed data | ✅ Written DDL, sample rows from the seed scripts and the justification exist, and two Mermaid ER diagrams (the three MySQL schemas, the MongoDB collections) are in `docs/database-design.md` section 11, rendered and parsed with Mermaid in `docs/evidence/S0/er-diagrams-render-*.txt` |
| R-4.1 | 4 | Guest: guest_id, first_name, last_name, email, phone, location, profile_photo_url, preferences, saved_properties_count, booking_count, profile_created_datetime | M | 6 | S1 | Schema + API | ✅ `docs/evidence/S1/us01-mysql-*` |
| R-4.2 | 4 | Host: host_id, name, email, phone, profile_photo_url, verification_status, response_rate, response_time, host_since, access_level | M | 6 | S1 | Schema + API | ✅ `docs/evidence/S1/us02-mysql-*` |
| R-4.3 | 4 | Property: property_id, host_id, title, description, property_type, address/location, capacity, bedrooms, bathrooms, amenities, nightly_price, cleaning_fee, availability, status, rating, review_count, created_datetime | M | 6 | S2 | Schema + API | ✅ `docs/evidence/S2/us11-*`, `docs/evidence/S2/host-listings-*` |
| R-4.4 | 4 | Reservation: reservation_id, property_id, guest_id, check_in, check_out, guest_count, price_breakdown, booking_datetime, status, cancellation_reason, optional guest_message | M | 6 | S6 | Schema + API | ✅ `docs/evidence/S6/us19-part2a-mysql-*` |
| R-4.5 | 4 | Message/conversation: message_id, thread_id, sender_id, receiver_id, timestamp, message_text, delivery_status | M | 6 | S10 | Schema + API | ✅ `docs/evidence/S10/messaging-e2e-run1-*` |
| R-4.6 | 4 | Review: review_id, reservation_id, property_id, guest_id, host_id, rating, review_text, created_datetime, response_text | M | 6 | S11 | Schema + API | ✅ `docs/evidence/S11/us05-backend-tests.txt` |
| R-4.7 | 4 | Availability block: availability_id, property_id, start_date, end_date, status, source, updated_datetime | M | 6 | S5 | Schema + API | ✅ `docs/evidence/S5/us13-availability-mysql-rerun-*` |

## 5 Client features

| ID | Sec | Requirement | Class | Stage | Slice | Evidence needed | St |
|---|---|---|---|---|---|---|---|
| R-5.1.1 | 5.1 | Guest: create / update / delete profile | M | 4, 9 | S1 | UI + API tests | ✅ `docs/evidence/S1/us01-*`, `docs/evidence/S1/profile-edit-delete-*` |
| R-5.1.2 | 5.1 | Guest: search + filter by location, dates, price range, property type, capacity, amenities, rating, availability | M | 9, 10 | S3 | UI + search tests | ✅ `docs/evidence/S3/us12-*`, `docs/evidence/S3/us42-*`, cache `docs/evidence/S2/us15-*` |
| R-5.1.3 | 5.1 | Guest: view details, save properties, request reservation, view reservation status | M | 9 | S3,S6 | UI e2e | ✅ `docs/evidence/S2/us44-*`, `docs/evidence/S2/us06-*`, `docs/evidence/S6/us45/` |
| R-5.1.4 | 5.1 | Guest: send/receive messages with hosts | M | 9 | S10 | UI e2e | ✅ `docs/evidence/S10/messaging-e2e-run1-*` (6 views, 0 axe violations) |
| R-5.1.5 | 5.1 | Guest: booking history, upcoming, cancellations, review prompts | M | 9 | S6,S7,S11 | UI e2e | ✅ `docs/evidence/S6/guest-cancel-*`, `docs/evidence/S11/us05-*`, trips page `frontend/src/pages/TripsPage.tsx` |
| R-5.1.6 | 5.1 | Guest analytics: bookings last 30 days, saved-property activity, reservation-status summary | M | 9, 14 | S12 | Dashboard on real data | ✅ `docs/evidence/S12/us46-*`, `docs/evidence/S12/us51-*` |
| R-5.2.1 | 5.2 | Host: create / update / delete listings | M | 9 | S2 | UI + API tests | ✅ `docs/evidence/S2/host-listings-*` |
| R-5.2.2 | 5.2 | Host: search, filter, edit owned listings | M | 9 | S2 | UI | ✅ `docs/evidence/S2/host-listings-*` |
| R-5.2.3 | 5.2 | Host: manage availability; view reservation requests | M | 9 | S5,S6 | UI | ✅ `docs/evidence/S5/us47/`, `docs/evidence/S6/us45/` |
| R-5.2.4 | 5.2 | Host: approve / decline / cancel reservations per project rules (rules are ours to define) | M | 2, 9 | S7 | State-machine doc + tests | ✅ `docs/evidence/S7/us20-*` |
| R-5.2.5 | 5.2 | Host: send/receive messages with guests | M | 9 | S10 | UI e2e | ✅ `docs/evidence/S10/messaging-e2e-run1-*` |
| R-5.2.6 | 5.2 | Host dashboard: occupancy, revenue, booking funnel, cancellations, ratings, response metrics | M | 9, 14 | S12 | Dashboard on real data | ✅ "Portfolio activity" on `/host` (`frontend/src/dashboard/ActivityAnalytics.tsx`, US-08, #104): occupancy, average price, cancellations, response time, funnel, revenue and rating trends. Backend: `docs/evidence/S12/us08-backend-tests.txt`; browser check at two widths, axe clean, API mocked: `docs/evidence/S12/us08-activity-browser-check.txt` |

## 6 Services, Kafka, envelope

| ID | Sec | Requirement | Class | Stage | Slice | Evidence needed | St |
|---|---|---|---|---|---|---|---|
| R-6.1 | 6 | User Service: POST /guests/{create,get,update,delete,search}; POST /hosts/{create,get,update} (8 endpoints) | M | 7, 9 | S1 | API doc + tests | ✅ 89 user-service tests: `docs/evidence/S1/us01-mysql-*`, `docs/evidence/S1/us02-mysql-*` |
| R-6.2 | 6 | Property Service: POST /properties/{create,get,update,delete,search,save,availability} (7) | M | 7, 9 | S2–S5 | API doc + tests | ✅ `docs/evidence/S2/`, `docs/evidence/S3/`, `docs/evidence/S5/` |
| R-6.3 | 6 | Booking Service: POST /bookings/{request,get,byProperty,byGuest,approve,decline,cancel} (7) | M | 7, 9 | S6–S8 | API doc + tests | ✅ `docs/evidence/S6/`, `docs/evidence/S7/` |
| R-6.4 | 6 | Messaging Service: POST /threads/{open,get,byUser}, /messages/{list,send} (5) | M | 7, 9 | S10 | API doc + tests | ✅ `docs/evidence/S10/` |
| R-6.5 | 6 | Review Service: POST /reviews/{create,get,byProperty,respond} (4) | M | 7, 9 | S11 | API doc + tests | ✅ `docs/evidence/S11/` |
| R-6.6 | 6 | Analytics & Logging: POST /events/ingest; GET /analytics/{properties/top,funnel,geo,host/dashboard,guest/dashboard} (6) | M | 7, 9 | S12 | API doc + tests | ✅ `docs/evidence/S12/us07-ingest-real-kafka-*`, `docs/evidence/S12/analytics-top-funnel-geo-*` |
| R-6.7 | 6 | AI Agent Service: POST /ai/requests; GET /ai/tasks/{task_id}; GET /ai/results/{task_id}; WebSocket /ai/tasks/{task_id}/stream (3 REST + 1 WS) | M | 7, 11 | S13–S15 | API doc + tests | ✅ `docs/evidence/S15/us33-part1-intake-real-*`, `docs/evidence/S15/us36-approval-real-*`, stream `docs/evidence/S15/us30-part1-*` |
| R-6.8 | 6.1 | Topic per domain event (e.g. property.viewed, property.saved, booking.requested, booking.approved, booking.cancelled, message.sent, review.created, payment.completed) | M | 7, 11 | S0+ | Topic list + producers/consumers | ✅ 21 topics and 21 dead-letter topics, all with real producers and consumers (`shared/event-contracts/topics.yaml`). `payment.completed` not built (gap G3) |
| R-6.9 | 6.1 | Consumer groups for scalability + fault tolerance | M | 7, 11 | S6, S9 | Group listing; scaling experiment | ✅ Consumer groups in use; 1 versus 3 consumers measured: `docs/evidence/perf/kafka/` |
| R-6.10 | 6.1 | ≥1 end-to-end async workflow: UI → event → Kafka → consumer updates DB → UI notification/status update | M | 9 | S6 | E2E test + recording of real run | ✅ `docs/evidence/S6/us19-part2b-e2e-*`; live status over WebSocket `docs/evidence/S6/us23/` |
| R-6.11 | 6.1 | Demonstrate retries and safe recovery from consumer failure | M | 11, 13 | S9 | See R-13.2 | ✅ `docs/evidence/S9/reliability-consumer-restart-*` |
| R-6.12 | 6.2 | One shared JSON envelope: event_type (matches/derivable from topic), trace_id (unchanged end to end incl. AI debate), timestamp (UTC), actor_id, entity{entity_type, entity_id}, payload, idempotency_key | M | 7 | S0 | JSON Schema in `shared/event-contracts` | ✅ `shared/event-contracts/envelope.schema.json`, `tests/unit/test_envelope.py` |
| R-6.13 | 6.2 | Validate envelope before publishing AND after consuming | M | 7, 11 | S0 | Unit tests (both directions) | ✅ `tests/unit/test_processor.py`; `docs/evidence/S0/smoke-20261112T234502Z.json` |
| R-6.14 | 6.2 | Malformed message → dead-letter topic (not accepted); DLT keeps original trace_id + failure reason | M | 7, 11 | S0, S9 | Raw DLT records | ✅ Malformed event goes to the dead-letter topic with its trace_id and reason: `docs/evidence/S9/reliability-malformed-event-*` |
| R-6.15 | 6.2 | Consumers safe under at-least-once delivery (idempotent) | M | 11 | S6, S9 | Duplicate-event test | ✅ `docs/evidence/S9/reliability-duplicate-event-*` |
| R-6.16 | 6.2 | Report count of rejected messages across load runs | M | 13 | S12 | Platform dashboard + perf report | ✅ Rejected-envelope count on the platform dashboard; perf report: no rejections from the load runs (the dead-letter topic holds earlier test messages) |
| R-6.17 | 6.2 | Prove validation/negative tests actually ran (a system that never rejects must show negative tests) | M | 13 | S0, S9 | Negative-test logs | ✅ Negative tests ran: `docs/evidence/S9/`, `docs/evidence/S0/smoke-20261112T234502Z.json` |

## 7 Agentic AI

| ID | Sec | Requirement | Class | Stage | Slice | Evidence needed | St |
|---|---|---|---|---|---|---|---|
| R-7.1 | 7.1 | Guest Request Parser: NL request → structured search requirements | M | 11 | S13 | Unit tests on sample requests | ✅ `docs/evidence/S13/golden-llm-after-fix-cold-*` (20 of 20 requests parsed correctly) |
| R-7.2 | 7.1 | Booking Assistant Chair: waits for opinions, asks follow-ups on disagreement, counts votes, publishes final; never privately calls an agent | M | 11 | S14 | Chair state machine + trace | ✅ `docs/evidence/S14/us28/` |
| R-7.3 | 7.1 | Property Matching Agent: scores each available property vs dates/budget/location/capacity/amenities; ranked list + score explanation | M | 11 | S13 | Scoring tests | ✅ `docs/evidence/S13/us26/` |
| R-7.4 | 7.1 | Review and Risk Agent: repeated cancellations, cleanliness complaints, missing amenities, unusual price, unresponsive host | M | 11 | S14 | Risk-rule tests | ✅ `docs/evidence/S13/us27/`; its inputs are now computed from booking and review events by the `ai-features` worker (`docs/evidence/S13/real-risk-features-20261206/`), no longer synthetic for real hosts; a host with fewer than 5 stays, reviews or responses still shows "not enough data" |
| R-7.5 | 7.1 | Fairness and Bias Auditor: skeptic; challenges whether a good property was ignored or an inappropriate signal influenced ranking; always receives ≥1 challenge | M | 11 | S14 | Round-1 records | ✅ `docs/evidence/S14/us28/` (the auditor is always challenged) |
| R-7.6 | 7.1 | Explanation Skill: plain-language reasons + remaining risks | M | 11 | S15 | Sample outputs; evidence-vs-generated split | ✅ `docs/evidence/S14/us29/`, `docs/evidence/S14/us35/` (evidence kept apart from generated explanation) |
| R-7.7 | 7.1 | Travel Coach: suggests nearby dates/locations/prices when nothing matches | O | 11 | — | Only if time allows | ⬜ Optional; not built |
| R-7.8 | 7.2 | Round 0: parser publishes requirements; Matching + Risk + **≥1 additional analysis agent** independently examine same pool, can't see each other, publish ranked list + reasons + confidence to debate.round.0 | M | 11 | S14 | Raw debate.round.0 records; isolation test | ✅ Matcher, value and risk use separate groups and do not read `debate.round.0`: `docs/evidence/S14/us28/`, `docs/evidence/S14/us31/` |
| R-7.9 | 7.2 | Round 1: chair identifies disagreements, records them, sends specific questions via debate.round.1 | M | 11 | S14 | Raw records | ✅ `docs/evidence/S14/us28/real-run-*` |
| R-7.10 | 7.2 | Round 2: challenged agents answer; every agent votes keep / switch / abstain with short reason citing stored evidence | M | 11 | S14 | Raw records | ✅ `docs/evidence/S14/us28/real-run-*` |
| R-7.11 | 7.2 | Final: consensus, or written decision rule when still split; chair publishes recommendation + confidence + rationale + risks + dissent note to ai.results; disagreement never hidden | M | 11 | S14 | Decision-rule doc; ai.results record | ✅ `docs/evidence/S14/us28/real-run-*` (decision rule in `docs/architecture.md` 5.2) |
| R-7.12 | 7.2 | Topics: ai.requests, debate.round.0/1/2, ai.results with the producer/consumer roles in the doc's table | M | 7, 11 | S14 | Topic/consumer-group listing | ✅ `shared/event-contracts/topics.yaml`, `docs/architecture.md` 5 |
| R-7.13 | 7.2 | Persist the complete debate; one trace_id from UI → Kafka → every round/challenge/vote → result → human approval; a reader can see why B beat A | M | 11 | S14, S15 | Mongo records; trace query | ✅ Recorder `docs/evidence/S15/us33-part3-*`; trace `docs/evidence/S12/us07-part3-*` |
| R-7.14 | 7.2 | A debate that always yields the same answer without disagreement fails the goal → seed data/agents must be able to disagree | M | 11 | S14 | Disagreement metric on benchmark | ✅ The chair recorded a disagreement challenge in 50 of 50 benchmark debates (mean disagreement score 0.555, 2.44 different first choices among three analysts) and 28 of 50 had a non-KEEP vote and a dissent note: `docs/evidence/S16/benchmark-final/README.md` |
| R-7.15 | 7.3.1 | Benchmark: 50 guest requests, ≥4 travel purposes/categories, fixed pool ≥200 properties | M | 11 | S13 | Dataset files + generator script | ✅ `evaluation/data/` (200 synthetic properties, 50 requests, 5 categories, generator `evaluation/generate_dataset.py`). Requests have no dates |
| R-7.16 | 7.3.1 | Two team members independently hand-label top-10 suitable properties **before** running the system; record disagreements; compute human agreement ceiling after adjudication | M | 11 | S13 | Label files with timestamps; adjudication log | 🟨 Both label files and the adjudication are committed before any system run (#159, #181, #187; runs started 2026-11-30T17:21Z, adjudication 16:52Z). **Not two independent human passes:** reviewer A's file says it started from an AI-generated draft that a team member reviewed and edited, and the adjudicator is also reviewer B. The reviewers shared 4.3 of 10 places on average and the same first choice on 3 of 50 requests. An independent human labeler is still needed |
| R-7.17 | 7.3.1 | Full debate on all 50: precision@10, recall@10, mean rank of human top choice | M | 11 | S14 | Eval script + raw outputs | 🟨 Run on all 50 requests through the live stack, after the adjudication: precision@10 0.476, recall@10 0.797, mean rank of the top choice 31.74 for the full debate with the auditor (`docs/evidence/S16/benchmark-final/`, `evaluation/results/`). Valid only as far as the labels are (R-7.16) |
| R-7.18 | 7.3.1 | Same 3 metrics for filter-count baseline (no model) | M | 11 | S13 | Baseline script | 🟨 Filter-count baseline on the same 50 requests: precision@10 0.492, recall@10 0.815, mean rank 31.32 (`docs/evidence/S16/benchmark-final/`). Valid only as far as the labels are (R-7.16) |
| R-7.19 | 7.3.1 | Explain cases where debate fails to beat baseline; diagnose, don't hide | M | 11 | S14 | `docs/ai-evaluation.md` | 🟨 The debate does not beat the baseline (precision lower in 8 requests, higher in 4, equal in 38; rank worse in 21, better in 12). Diagnosed from the stored round 0 messages: the chair counts a property an agent did not list as 0, so properties listed by one agent drop out of the debate's top ten, in all 8 lower-precision requests; also hidden requirements and a strict adjudication: `docs/evidence/S16/benchmark-final/README.md`. A variant of the fix (unlisted counted at the agent's last listed score) was tried and did not help: `docs/evidence/S16/consolidation-experiment-20261206/` |
| R-7.20 | 7.3.1 | Results table: filter-count baseline · single-agent matching · full debate w/o Bias Auditor · full debate with Bias Auditor · human agreement ceiling | M | 11 | S14 | Table from real runs only | 🟨 The table (human "ceiling", baseline, single-agent matching, debate without and with the auditor) is in `docs/evidence/S16/benchmark-final/README.md` and `metrics/main/metrics.csv`. The "ceiling" is below the systems, so it is not an upper bound here; valid only as far as the labels are (R-7.16) |
| R-7.21 | 7.3.2 | ≥30 generated recommendations/explanations categorised approved as-is / edited / rejected, with reasons | M | 11 | S15 | Approval records in Mongo | 🟨 35 recommendations decided in the app by one reviewer: 25 approved, 0 edited, 10 rejected; reject reasons not saved: `docs/evidence/S15/d9-approval-study/` |
| R-7.22 | 7.3.3 | 3 wrong-system cases traced through round messages | M | 11 | S14 | Case write-ups | 🟨 Three cases traced through the round messages, from the benchmark run: R-015, R-014, R-046 (`docs/qualitative-cases.md` cases 1 to 3, `docs/evidence/S16/benchmark-final/b5-cases-1-3.json`). Judged against the adjudication (R-7.16 caveat) |
| R-7.23 | 7.3.3 | 3 cases where the Fairness Auditor changed the outcome (objection, justified?, counterfactual without it) | M | 11 | S14 | Case write-ups | 🟨 Three cases with objection, whether it was justified and the replay without the auditor (`docs/qualitative-cases.md` cases 4 to 6, `docs/evidence/S16/b5/`): case 4 found in stored debates, cases 5 and 6 constructed on purpose. The auditor changed no recommendation in the 50 benchmark debates |
| R-7.24 | 7.3.3 | 1 deadlock case with forced resolution, dissent note, evaluation of chair weighting | M | 11 | S14 | Case write-up | 🟨 One deadlock forced by the written rule (`docs/qualitative-cases.md` case 7, `docs/evidence/S16/b5/deadlock-run.json`), constructed on purpose (a delayed risk agent, then all three remaining agents abstained); the outcome stored for that run is `PARTIAL`; since #213 such a tie is stored as `DEADLOCK_FORCED` (unit tests in `test_chair_decision.py`), but the live run was not repeated |
| R-7.25 | 7.4 | FastAPI endpoints: AI requests, status, result, **approval, rejection** (approve/reject endpoint names are not specified in 6 — see Gap G2) | M | 7, 11 | S15 | API doc + tests | ✅ `docs/evidence/S15/us36-approval-real-*`, `docs/evidence/S15/us50-*` |
| R-7.26 | 7.4 | WebSocket or server push streams debate progress to UI | M | 11 | S15 | WS latency measurements | ✅ `docs/evidence/S15/us30-part1-*`; AI stream plumbing p50 270 ms with stand-in agents (`docs/evidence/perf/ai/`) |
| R-7.27 | 7.4 | Kafka integration on the five AI topics | M | 11 | S14 | See R-7.12 | ✅ `docs/evidence/S14/us28/`, `docs/evidence/S15/us33-part4-stream-real-*` |
| R-7.28 | 7.4 | One multi-step workflow coordinated by the chair | M | 11 | S14 | Demo | ✅ `docs/evidence/S14/us28/real-run-*` |
| R-7.29 | 7.4 | Human approval for ≥1 host- or guest-facing recommendation | M | 11 | S15 | Approval record | ✅ `docs/evidence/S15/us36-approval-real-*`, `docs/evidence/S15/us50-recommendation-decision-*` |
| R-7.30 | 7.4 | Persist task traces, round results, votes, status transitions, errors | M | 6, 11 | S14 | Mongo collections | ✅ `docs/evidence/S16/us34-part2-plan-real-mongo-*`, `docs/evidence/S15/us33-part3-*` |
| R-7.31 | 7.4 | UI shows which agents published, what each proposes, when challenge issued, when verdict arrives — not just a spinner | M | 4, 11 | S15 | UI recording of real run | 🟨 Browser checks at 3 widths (`docs/evidence/S15/us30-*`) ran with stand-in agents; not re-run on the real agents |
| R-7.32 | 7.5.1 | Harness workflow state: waiting, planning, in debate, awaiting approval, completed, failed, timed out | M | 11 | S16 | State-transition log | ✅ `docs/evidence/S16/us34-part4-timeout-real-*` (state history with reasons) |
| R-7.33 | 7.5.1 | Harness message routing; debates stay separate | M | 11 | S14, S16 | See R-13.11 | ✅ `docs/evidence/S14/us31/` |
| R-7.34 | 7.5.1 | Input/output checks: required fields, valid property IDs, scores, reasons, trace_id | M | 11 | S16 | Invalid-output rejection test | ✅ A deliberately invalid matcher response is rejected: `docs/evidence/S16/us39/` |
| R-7.35 | 7.5.1 | Reliability: timeouts, bounded retries, idempotency, DLT | M | 11 | S16 | Tests | ✅ `docs/evidence/S16/us39/`, `docs/evidence/S9/` |
| R-7.36 | 7.5.1 | Safety: agents cannot confirm booking, change availability, send message, or take other external action without human approval | M | 11 | S16 | Negative test: agent attempts action → blocked | ✅ `ActionGuard` tests: `services/ai-service/tests/test_harness.py`; the booking worker's approval guard now has its writer, `booking-ai-approvals`, which records `ai.results.approval` (#184, `docs/evidence/S16/ai-approval-guard/`: before, an approved AI recommendation was rejected with `INVALID_AI_APPROVAL`; after, it is booked and host-approved) |
| R-7.37 | 7.5.1 | Observability: plan, tool calls, messages, errors, reflection notes, votes, result saved so task is reconstructable | M | 11 | S16 | Trace reconstruction script | ✅ Trace explorer and trace reconstruction: `docs/evidence/S12/us07-part3-*` |
| R-7.38 | 7.5.2 | Human-readable plan with plan_id linked to trace_id; each step has input, expected output, responsible agent, status; dependent steps gated on prior completion; failure ⇒ retry / skip-with-explanation / safe stop; final trace shows original plan + changes | M | 11 | S16 | Plan record + diff | ✅ `docs/evidence/S16/us34-part2-plan-real-mongo-*`, `docs/evidence/S16/b6/` (plan on the task page) |
| R-7.39 | 7.5.3 | Reflection: constraint, evidence, risk, conflict, action checks; bounded cycles; **measure** whether it improves accuracy/latency/approval rate | M | 11 | S16 | Before/after metrics | 🟨 Live reflection in matcher and risk (`docs/evidence/S16/b2/`) and measured over the 50 requests with reflection on and off (`docs/evidence/S16/benchmark-final/reflection-comparison-50.json`): no recommendation or ranking changed, both agents answered KEEP in all 50 debates; one live case where a check catches a problem and revises: `docs/evidence/S16/reflection-live-case-20261206/` (the risk agent's constraint check drops two wrong-type listings, REVISE, and the runner-up changes from a condo to none), median latency 189.5 ms on and 196 ms off. Since #165 the pool holds nothing the checks would remove, so reflection showed no benefit on this benchmark |
| R-7.40 | 7.5.4 | Self-improvement: feedback stored with trace_id/recommendation/decision/reason; versioned change (e.g. matcher-v2); eval vs previous version + baseline on fixed set; manual approval to promote; old version kept for rollback; 1 accepted example + 1 rejected-as-unreliable example | M | 11 | S16 | Version registry; eval comparison | ✅ Feedback route, versioned registry, promote and rollback (`docs/evidence/S16/b1/`); one change from recorded feedback: value-v2 from the D9 approval study rows 17 to 35, with rows 1 to 16 rejected as unreliable (approved without checking), measured on the 50 requests before and after (`docs/evidence/S16/b4/`, `benchmark-final/value-v2-comparison-50.json`): no net change in precision, recall or rank, so it was not promoted. The US-40 report is synthetic; the system's own feedback collections were empty |
| R-7.41 | 7.5.5 | Demo: one request through harness (plan → Kafka agents → reflection → chair → human); plan/trace_id/agent status/result in dashboard; deliberate invalid response rejected; deliberate delayed agent → timeout + safe continuation; before/after metric for one improvement; explain actions prohibited without approval | M | 14 | S16 | Demo checklist | 🟨 Plan and trace in the dashboard (`docs/evidence/S16/b6/`), invalid and delayed agent (`docs/evidence/S16/us39/`), version switch (`docs/evidence/S16/b1/`), before and after metric (`docs/evidence/S16/b4/`) |

## 8 Analytics, 9 Performance, 10 Reliability, 11 Demo

| ID | Sec | Requirement | Class | Stage | Slice | Evidence needed | St |
|---|---|---|---|---|---|---|---|
| R-8.1 | 8 | Guest dashboard: bookings/30d, status summary, saved-property activity, avg match score, recommendation approvals | M | 14 | S12 | Real-data charts | ✅ `docs/evidence/S12/us46-*`; average match score checked against the matcher (US-08) |
| R-8.2 | 8 | Host dashboard: views→booking funnel, occupancy, avg nightly price, revenue trend, cancellations, rating trend, response time | M | 14 | S12 | Real-data charts | ✅ All seven host measures are on `/host` (see R-5.2.6); same evidence, the browser check used a mocked API |
| R-8.3 | 8 | Platform dashboard: events by topic, consumer lag, throughput, error/retry counts, DLT messages, avg workflow latency, rejected-envelope count | M | 14 | S12 | Real-data charts | ✅ `docs/evidence/S12/ops-dashboards-20261130T015559Z.txt`, `docs/evidence/S12/us24-part2-platform-real-*` |
| R-8.4 | 8 | AI dashboard: agent publication timeline, disagreement size, challenge count, votes, dissent rate, precision@10, recall@10, human approval categories | M | 14 | S12, S15 | Real-data charts | 🟨 `/ops/ai` on real data (`docs/evidence/S12/ai-dashboard-browser-*`); the benchmark run was written to the dev MongoDB on 2026-11-30 (`--persist-mongo`), so precision@10 and recall@10 should show; the dashboard was not re-captured with them. "Debates with a disagreement" counts distinct debates (#177) |
| R-8.5 | 8 | Dashboards combine DB records + Kafka events + service logs + AI traces (no static sample charts) | M | 14 | S12 | Charts change when system is exercised | ✅ `docs/evidence/S12/us46-us48-real-stack-audit-*` (real services, not mocks) |
| R-8.6 | 8 | Persist trace_id, event_type, service name, timestamp, latency, status, error details for every important workflow step | M | 5, 9 | S0, S12 | Event-log collection/table | ✅ `docs/evidence/S12/us24-part1-event-log-real-*` |
| R-8.7 | 8 | Dashboard filterable by trace_id to show one full booking/recommendation journey | M | 14 | S12 | Demo | ✅ `docs/evidence/S12/us07-part3-trace-real-mongo-*`; trace explorer at `/ops/trace` |
| R-9.0 | 9 | JMeter or equivalent; record workload, concurrency, duration, machine config, dataset size; repeatable | M | 13 | — | Test plans + commands | ✅ JMeter 5.6.3 for search, booking and AI intake (`tests/performance/jmeter/`); Kafka scaling, indexes and AI stream use custom scripts. Dashboards in `docs/evidence/perf/jmeter-20261129/dashboards/` and `docs/evidence/perf/four-configs-20261130/` |
| R-9.1 | 9 | Property search: throughput, avg, p50, p95, p99, error rate under increasing concurrency | M | 13 | S3, S4 | Graph + raw CSV | ✅ `docs/evidence/perf/jmeter-20261129/search-pass2/` (1 to 100 users, 20,127 listings) |
| R-9.2 | 9 | Booking request: end-to-end API → Kafka consumer → DB time | M | 13 | S6 | Graph + raw | ✅ `docs/evidence/perf/jmeter-20261129/booking/` (25 users at most; no synchronous baseline exists) |
| R-9.3 | 9 | AI debate: time to first agent update, to challenge, to verdict, WebSocket delivery latency | M | 13 | S14, S15 | Graph + raw | ✅ 10 real debates (all agents, `qwen3:8b`): first opinion median 8.12 s, first challenge 8.24 s, verdict 8.86 s, explanation 28.90 s; WebSocket delivery median 370 ms, p95 524 ms over 180 live messages (`docs/evidence/perf/ai-debate-real-20261205/`, `docs/performance-report.md`). Both model calls hit their deadlines in all 10, so the first update and the explanation measure the 8 s and 20 s timeouts |
| R-9.4 | 9 | Kafka scaling: 1 consumer vs multiple consumers and consumer groups | M | 13 | S9 | Graph + raw | ✅ `docs/evidence/perf/kafka/` (1 versus 3 consumers and 2 groups on the event logger; the booking worker was not scaled) |
| R-9.5 | 9 | DB indexing: search latency with vs without selected indexes | M | 13 | S3 | Graph + `EXPLAIN` output | ✅ `docs/evidence/perf/index/` (with and without indexes, plans in `index_explain.txt`) |
| R-9.6 | 9 | Failure recovery: retry duration, duplicate prevention, DLT count, final consistency after consumer restart | M | 13 | S9 | Logs + queries | 🟨 Existing evidence only (`docs/evidence/S9/`, `docs/evidence/S15/us33-part3-*`); not re-measured for the report |
| R-9.7 | 9 | Graphs + configuration comparison; explain bottlenecks, scaling, trade-offs; state config used for final demo and why | M | 13 | — | `docs/performance-report.md` | ✅ `docs/performance-report.md` incl. the one-workload four-configuration comparison (`docs/evidence/perf/four-configs-20261130/`) and the demo configuration |
| R-10.1 | 10 | Meaningful HTTP codes/bodies: invalid input, unavailable property, date conflict, duplicate booking request, unauthorized action, service failure | M | 7, 9 | all | Error-path tests | ✅ Error-path tests per service: `docs/evidence/S1/`, `docs/evidence/S6/`, `docs/evidence/S7/`, `docs/evidence/api-contract/` |
| R-10.2 | 10 | Idempotency keys for booking requests, approval actions, and Kafka consumers | M | 7, 9 | S6, S7 | Duplicate-request tests | ✅ `docs/evidence/S6/us19-*`, `docs/evidence/S7/us20-*`, `docs/evidence/S9/reliability-duplicate-event-*` |
| R-10.3 | 10 | Retries with bounded backoff for transient failures | M | 11 | S9 | Retry logs | ✅ `docs/evidence/S0/smoke-20261112T234502Z.json` (retries at 0.5 s and 1 s) |
| R-10.4 | 10 | Malformed / permanently failing → DLT with original trace_id + reason | M | 11 | S9 | DLT records | ✅ `docs/evidence/S9/reliability-malformed-event-*` |
| R-10.5 | 10 | Prevent double booking via DB constraints or transactional checks | M | 6, 9 | S8 | See R-13.1 | ✅ `docs/evidence/S7/`, `docs/evidence/S5/` |
| R-10.6 | 10 | Record state transitions so a reservation can be reconstructed after restart | M | 6, 9 | S6, S7 | Transition-history table + replay query | ✅ `docs/evidence/S9/us22-recovery-*`, status history table |
| R-10.7 | 10 | Tests: ≥1 service outage, consumer restart, duplicate event, malformed event, unavailable-date conflict | M | 13 | S8, S9 | Automated + manual evidence | ✅ All five: `docs/evidence/S9/reliability-*` (`make test-reliability`) |
| R-11.1 | 11 | Recommended demo flow (search → AI request → independent opinions → chair questions → auditor challenge → votes → ai.results → live UI → approve/edit/reject → booking via Kafka → host approves → dashboard with trace) | M (as demo script) | 14 | all | Demo | 🟨 Every step exists |

## 12 Submission checklist (cross-reference — each box maps to rows above)

| # | Checklist item | Covered by |
|---|---|---|
| 1 | API design doc incl. endpoints, examples, errors, envelope | R-2.A, R-6.1–6.7, R-6.12 |
| 2 | Architecture diagram: client, services, topics, DBs, workers, AI agents | R-1.1, R-3.2, R-7.12 |
| 3 | MySQL + Mongo scripts, schema diagrams, indexes, samples | R-3.6–3.10 |
| 4 | Working guest + host journeys | R-5.1.*, R-5.2.* |
| 5 | Working search, availability, booking, messaging, review, dashboard | R-6.1–6.6, R-8.* |
| 6 | Topic list, producers/consumers, groups, retries, idempotency, DLT evidence | R-6.8–6.17, R-10.* |
| 7 | FastAPI agent service, WS, traces, rounds, votes, dissent, approval | R-7.25–7.31 |
| 8 | 50-request benchmark w/ two labels, adjudication, baseline, P@10, R@10, mean rank, qualitative cases | R-7.15–7.24 |
| 9 | Performance report with reproducible settings/graphs/comparisons | R-9.* |
| 10 | Automated tests: service logic, envelope validation, idempotency, duplicate-booking prevention, failure recovery | R-6.13, R-6.15, R-10.2, R-10.7, R-13.1, R-13.2 |
| 11 | Contributions page mapping every slice to owner + commits | R-2.1 (→ `docs/contributions.md`) |
| 12 | Presentation + demo: architecture, schemas, workflow, dashboards, evaluation, performance, limitations | R-2.E, R-11.1 |

## 13 Human-reasoning features

| ID | Sec | Requirement | Class | Stage | Slice | Evidence needed | St |
|---|---|---|---|---|---|---|---|
| R-13.1 | 13.1 | **CORE 1 — Concurrent double-booking prevention.** Two guests, same property+dates, near-simultaneous; at most one valid confirmed reservation. Choose + justify strategy (txn / row lock / optimistic lock / Kafka ordering / holds). Run concurrent test showing success, rejection, DB state, trace IDs. Two confirmed bookings = correctness failure | M | 5, 6, 9, 13 | S8 | Repro script, DB dump, trace IDs, rejected alt + trade-off | ✅ 10 simultaneous approvals give 1 CONFIRMED; 50 requests give 1 CONFIRMED and 49 REJECTED: `docs/evidence/S7/`, `docs/evidence/S5/`. Not re-run by a second person |
| R-13.2 | 13.2 | **CORE 2 — Kafka consumer failure & recovery.** Stop booking consumer after Kafka has the event, restart; event still available; no duplicate reservation; show offsets, retry behavior, idempotency records, final DB consistency; explain failure *before* vs *after* DB write | M | 9, 11, 13 | S9 | Repro script; offsets before/after; idempotency table | ✅ `docs/evidence/S9/reliability-consumer-restart-*`. Not re-run by a second person |
| R-13.3 | 13.3 | Dynamic availability conflict resolution: two updaters, same property, ~same time; define detection + winner/merge; enforced by DB/service logic; discuss stale reads, ordering, retries | T | 6, 9 | S5 | Concurrent test + design note | ✅ At the availability ledger (50-way race: 1 success, 49 conflicts): `docs/evidence/S5/`. Not yet through the booking path |
| R-13.4 | 13.4 | Real-time collaborative booking state: Guest B books dates while Guest A is viewing → A's UI updates via Kafka + WebSocket with no refresh; A cannot submit stale success; measure notification latency | T | 9, 13 | S6, S8 | Two-browser recording; latency numbers | ✅ The booking page warns within a median 195 ms (p95 303 ms): `docs/evidence/S6/us23/`; a stale booking is refused with 409 (`docs/evidence/S5/`, `docs/evidence/S7/`) |
| R-13.5 | 13.5 | AI disagreement: define how disagreement is measured; chair decides when challenge required; votes/abstentions/dissent persisted; resolution reproducible from stored messages (implied M by R-7.11, R-7.14) | T (≈M) | 11 | S14 | Disagreement metric; replay script | ✅ Disagreement metric in `docs/architecture.md` 5.2; votes and dissent persisted; replay audit `docs/evidence/S14/us31/` |
| R-13.6 | 13.6 | Explainable comparison: recommended vs ≥1 rejected alternative; why ranked higher; influencing factors; who disagreed; change one weight → rerun → ranking changes; separate measured evidence from generated explanation | T | 11 | S15 | Before/after ranking; evidence/explanation split | ✅ `docs/evidence/E2/us32/` (factor deltas against the winner, flipping change re-run), `docs/evidence/S14/us35/`, and the "Why not another property?" panel on the recommendation card (`frontend/src/assistant/WhyNot.tsx`) |
| R-13.7 | 13.7 | Human-designed fairness tests: adversarial cases (expensive, popular neighborhoods, highly reviewed hosts, property types, more-history hosts); label acceptable/unfair/inconclusive; modify scoring/audit rule if unfair; show original → objection → revised result | T | 11 | S14, S16 | Test catalog + before/after | 🟨 Five adversarial cases exist only as synthetic fixtures (`docs/evidence/S16/us40/`); not run on the real agents |
| R-13.8 | 13.8 | Search-strategy trade-off: ≥2 strategies (e.g. MySQL indexed, Mongo filter, full-text, cached), same dataset+workload; latency, throughput, memory/resource use, error rate; choice backed by data. (Overlaps R-9.1/R-9.5 → cheap to include) | T (rec.) | 10 | S3, S4 | Comparison table + graphs | ✅ Cached, uncached and no-index search on one workload: `docs/evidence/perf/jmeter-20261129/`, `docs/evidence/S4/us16/`. MongoDB and full-text search were not compared |
| R-13.9 | 13.9 | **CORE 4 — Redis cache invalidation.** Cache search results or availability; show hit + miss; change price/availability → no stale data; measure speedup + invalidation cost; explain behavior when cache unavailable | M | 10 | S4 | Repro script; before/after latency; Redis-down test | ✅ `docs/evidence/S2/us15-*`, `docs/evidence/perf/us16-noindex-invalidator-*` (hit and miss, no stale data, Redis down, 12 to 23 times the throughput) |
| R-13.10 | 13.10 | **CORE 5 — Agent timeout & partial results.** Delay/kill one agent; detect via defined deadline; record missing agent + reason; continue if protocol allows; final result carries limitation/dissent note; report latency + quality effect | M | 11 | S16 | Repro script; trace; metrics | ✅ `docs/evidence/S16/us39/` |
| R-13.11 | 13.11 | **CORE 3 — Three concurrent debates with trace isolation.** No chair consumes another's messages; votes/rounds tied to correct trace_id; final result references correct pool+request; explain Kafka key/partition/topic/correlation strategy; mixed trace or wrong-property result = correctness failure | M | 11, 13 | S14 | Concurrent-run script; per-trace Mongo audit | ✅ `docs/evidence/S14/us31/` (3 concurrent debates and a 51-debate replay audit); `tests/concurrency/test_concurrent_debates_real.py` |
| R-13.12 | 13.12 | Live instructor change request (e.g. pet-friendly filter, cancellation rule, min host rating, weights): identify affected service/event contract; implement, run test/workflow, explain ripple effects incl. migration, cache invalidation, dashboard | M (prep) | 14 | — | "Change-impact checklist" | 🟨 Change-impact checklist written (`docs/change-impact.md`: pet-friendly, cancellation rule, minimum host rating, recommendation weights: affected service, contract, cache, database, dashboard and the proving command) |
| R-13.13 | 13.13 | Evidence pack: source + automated tests per feature; reproducible command/script for every concurrency/failure/cache/benchmark test; raw Kafka records, offsets, DB queries, logs, trace IDs, screenshots from the real system; design explanation + ≥1 rejected alternative + observed trade-off; live demo of ≥1 failure + ≥1 concurrent case; statement of which features are mandatory vs extensions | M | all | all | `tests/*` + `docs/` evidence folders | 🟨 Code, tests and raw evidence exist per core feature; second-person re-runs and the live failure and concurrent demo are still to do |
| R-13.14a | 13.14 | Team proposes **three original** extension features (purpose, user benefit, services/tech, implementation challenges, feasibility) — must not copy the doc's examples | X | 1, 3 | TBD | `docs/extensions-proposal.md` (drafted; team to edit + build E1–E3 minimum depth) | ✅ `docs/extensions-proposal.md`; E1 waitlist (`docs/evidence/E1/us10/`), E2 why-not (`docs/evidence/E2/us32/`), E3 viewer presence (`docs/evidence/S4/us17-*`) |
| R-13.14b | 13.14 | The five core features (R-13.1, 13.2, 13.9, 13.10, 13.11) are mandatory for every team; other 13 features assignable/extensions but completion must be documented with evidence | M | all | — | Feature-status table in `docs/project-progress.md` | ✅ Feature-status table in `docs/project-progress.md` |
| R-13.15 | 13.15 | Verification rule: credit only if team can explain design, reproduce the result, and answer a follow-up on a failure/trade-off; no static screenshots/videos/hard-coded responses | M | all | all | Live demo + every owner able to explain | 🟨 No one has re-run the core challenges besides their owner |

## Items NOT in the professor's document (class P — our choices)

| ID | Item | Status of our proposal |
|---|---|---|
| P-1 | **Python 3.12 + FastAPI for all services and workers** (FastAPI is required for the AI service by 7.4; using it everywhere is ours — one language for five beginners; replaces the earlier Node/Express idea) | Keep |
| P-2 | React + TypeScript + Tailwind (React is "recommended or similar") | Keep |
| P-3 | Docker + Docker Compose | Keep for MySQL, MongoDB, Redis and Kafka. The services run as processes from `scripts/run_services.sh`; the README quick start is the "deployment instructions" (R-2.B) |
| P-3b | ~~Locust as the "JMeter or equivalent" load tool~~ **Changed 2026-11-29: Apache JMeter** (JDK 21 + JMeter 5.6.3 now installed; Locust runner removed 2026-12-04) | Use JMeter for the load tests the brief names; say which tool produced each number in the performance report |
| P-4 | Local single-node Kafka (KRaft) | Keep — default |
| P-5 | Confluent Cloud on AWS | **Defer / optional** — not required; adds cost + credentials risk |
| P-6 | GitHub Actions CI (lint, type-check, unit/integration, schema validation, build) | Keep a lean CI — good practice and supports R-13.13 reproducibility |
| P-7 | GitHub Actions **CD** + live AWS deployment | **Defer / optional** — doc asks only for "deployment instructions"; confirm with instructor |
| P-8 | OpenAPI / Swagger | Keep — satisfies R-2.A format-agnostically |
| P-9 | Redis — *the doc itself requires Redis* (R-13.9); only the choice of what to cache is ours | Mandatory |
| P-10 | Extra topics/services we will need (booking.declined, property.updated, availability.updated, `*.dlq`, realtime/notification gateway) | Justify in ADRs (Stage 5/7) |

## Gaps / ambiguities found in the professor's document

Resolved with stated assumptions — see `docs/stage-1-requirements-analysis.md` 10 (G1–G11).

| ID | Gap |
|---|---|
| G1 | Two sections are both numbered 13.14 |
| G2 | 7.4 requires AI approve/reject endpoints, but the 6 endpoint table only names 3 REST + 1 WS |
| G3 | `payment.completed` is listed as an example topic but no payment feature is specified |
| G4 | Authentication/authorization not specified, yet 10 requires "unauthorized actions" errors and Host has `access_level` |
| G5 | Reservation lifecycle and "project rules" for approve/decline/cancel are left to us |
| G6 | The "additional analysis agent" is unspecified; unclear if Fairness Auditor also publishes in Round 0 |
| G7 | "Mean rank of human top choice" undefined when the top choice isn't in the returned top 10 |
| G8 | With exactly 10 labeled items and 10 returned, precision@10 = recall@10 — labeling protocol needs definition |
| G9 | Agent deadlines/timeouts and retry limits are unspecified |
| G10 | Whether live AWS deployment is expected (doc says only "deployment instructions") |
