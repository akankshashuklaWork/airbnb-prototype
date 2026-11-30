# Demo rehearsal script (D8, R-11.1, R-13.12, R-13.13, R-13.15)

Run this with the whole team at least once before the demo, on the machine that will present. It follows the professor's recommended flow (brief section 11), adds one failure case, one concurrent case and one live change request, and says what each owner must be able to explain. Fill in the table at the end while you run it; a step that was not run is not "passed" (project rule 2). Save the filled copy under `docs/evidence/D8/`.

## 0. Before you start (10 minutes)

| Check | Command | Expect |
|---|---|---|
| Docker has the memory | Docker Desktop, Settings, Resources | 16 GB (the README asks for it; 8 GB has been seen to be tight) |
| Infrastructure | `make up && make topics` | MySQL, MongoDB, Redis and Kafka healthy; 21 topics and 21 dead-letter topics |
| Model | `ollama pull qwen3:8b`, keep Ollama running | `curl -s localhost:11434/api/tags` lists it |
| Parser settings | in `.env`: `SEMANTIC_CACHE=1`, `PARSER_TIMEOUT_S=150`, `PARSER_DEADLINE_S=200` | With the shipped 8 s and 20 s deadlines `qwen3:8b` on a CPU times out and every parse falls back to the rules (`docs/performance-report.md`) |
| Services | `make services-up`, then `make services-status` | every API, worker and the seven agents running |
| Frontend | `cd frontend && npm run dev` | http://localhost:5173 |
| Data | `.venv/bin/python tests/performance/seed_properties.py --count 2000`, and sign up one guest and one host | San Jose listings at many prices, with and without parking and a kitchen |
| Restart agents after any load test | `scripts/run_services.sh down && scripts/run_services.sh up` | the recorder and agents can get stuck after heavy load |

If any row fails, stop and fix it; do not rehearse on a half-started stack.

## 1. The guest journey (brief section 11, steps 1 to 10)

Use dates ahead of today so the parser can read them.

| # | Do | Expect | Evidence to point at |
|---|---|---|---|
| 1 | Open `/assistant`, type: "Two nights in San Jose from 2026-12-11 to 2026-12-13 for 2 guests, under $250 per night, with parking and a kitchen, rating at least 4.5" | the requirements chips show city, guests, budget, parking, kitchen and the rating; the pool holds only listings that meet them (PR #165) | `docs/evidence/S13/pool-hard-constraints-live-*` |
| 2 | Watch the debate on the task page | which agents have published, what each proposes, the challenge, the votes, then the verdict (not a spinner) | `docs/evidence/S15/us30-*` |
| 3 | Open the plan panel, then the trace link | plan with 7 steps and its `plan_id`; the trace explorer shows the same `trace_id` end to end | `docs/evidence/S16/b6/` |
| 4 | On the recommendation card press "Why not property-…?" for the runner-up | rank, factors that differ, the smallest change that would put it first | `docs/ui-pages/why-not.md` |
| 5 | Approve (or edit, or reject with a reason) | the decision is stored; the card closes | `docs/evidence/S15/us36-approval-real-*` |
| 6 | Open the recommended property and request the same dates | `202 PROCESSING`, then the status page turns Pending without a refresh | `docs/evidence/S6/us19-part2b-e2e-*` |
| 7 | As the host, open `/host`, approve the request | the guest's status page turns Confirmed live (target under 2 s) | `docs/evidence/S6/us23/` |
| 8 | Open `/dashboard` (guest), `/host` "Portfolio activity", `/ops/platform`, `/ops/ai`, `/ops/trace/<trace_id>` | numbers move after steps 1 to 7; the trace shows the booking and the AI journey | `docs/evidence/S12/` |

## 2. One failure case: kill the booking worker (core challenge 2)

1. Note the worker: `cat .run/booking-worker.pid`. Stop it hard: `kill -9 $(cat .run/booking-worker.pid)`.
2. As a guest, request a booking. The page answers `202` because the API only publishes.
3. Show the message waiting: `docker exec rental-kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:19092 --describe --group booking-worker` (lag above 0).
4. Restart: `scripts/run_services.sh up`. Replacement waits for Kafka to hand the partition over (the worker sets a 10 s session timeout, `BOOKING_SESSION_TIMEOUT_MS`).
5. Expect exactly one reservation for that request and lag back to 0. Say what happens if the worker dies before the database write (redelivered, handled once) and after it (redelivered, found in `processed_events`, skipped): `tests/failure-recovery/README.md`.
6. If the live kill is flaky on the day, run the recorded version instead: `make test-reliability` (five tests, evidence in `docs/evidence/S9/`).

## 3. One concurrent case

* **Double booking:** `.venv/bin/python -m pytest services/property-service/tests/test_availability_mysql.py -k "50_guests" -v -s` (50 guests reserve the same nights, exactly one wins) and `services/booking-service/tests/test_actions_mysql.py -k concurrent` (ten simultaneous approvals confirm one). Show the database row set: `calendar_nights PRIMARY KEY (property_id, night)` is the guard (`docs/database-design.md` section 5).
* **Three debates at once:** `cd services/ai-service && ../../.venv/bin/python -m app.harness.debate_check run --debates 3 --contamination`, then `... debate_check audit --recent 50`. Explain the key: every AI topic is keyed by `trace_id` (ADR-005).

## 4. Agent timeout and an invalid response (core challenge 5, R-7.41)

Start the AI service with `AI_FAULT_INJECTION=1`, then `cd services/ai-service && ../../.venv/bin/python -m app.harness.fault_check`. Expect a deliberately invalid matcher response rejected, a delayed risk agent dropped at its deadline, and a final result that lists the missing agent and a limitation (`docs/evidence/S16/us39/`).

## 5. Live change request (R-13.12)

Pick two of the four in `docs/change-impact.md` at random and do them against a clock (10 minutes each): name the owning service and contract, make the change, run the one check, say what else it touches (migration, cache, dashboard). Practise the pet-friendly one first because it crosses the most layers. Revert afterwards (`git restore`, and delete any row you inserted).

## 6. Who explains what (brief 13.15)

A feature only counts if its owner can explain the design, reproduce the result and answer a follow-up on a failure or trade-off. From `docs/contributions.md`: each person demos and explains their own slice, and **a second person re-runs it**, because nobody except the owner has re-run the core challenges yet.

| Area | Owner (`docs/contributions.md`) | Second person re-runs it | Follow-up they must answer |
|---|---|---|---|
| Double booking, consumer recovery, booking | Akanksha Shukla | | Why a primary key and not a lock; what if the worker dies after the write |
| Listings, search, Redis cache | Shrusti Shetty | | How a price change invalidates the cache; what happens with Redis down |
| Profiles, harness, plan, semantic cache | Pragnaya Priyadarshini | | What the harness refuses; why the facts check beats similarity alone |
| AI parser, matcher, chair, debate | Kshitija Shinde | | How disagreement is measured; what the written rule does on a deadlock |
| Messaging, reviews, presence, benchmarks | Pragya Apurva | | How a message reaches the other browser; what the JMeter runs do and do not show |

## 7. Record of this run

Fill in while running; keep the evidence file next to it.

| Step | Run by | Result (pass, fail, not run) | What was seen | Evidence file or screenshot |
|---|---|---|---|---|
| 0 environment | | | | |
| 1 to 8 guest journey | | | | |
| 2 failure case | | | | |
| 3 concurrent case | | | | |
| 4 timeout and invalid response | | | | |
| 5 live change (which two) | | | | |
| 6 second-person re-runs | | | | |

Anything marked fail or not run goes into `docs/project-progress.md` as open, not as done.
