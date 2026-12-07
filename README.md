# Airbnb Prototype

*A distributed rental and booking platform, with AI agents that debate your stay before a human approves it. SJSU Distributed Systems course project.*

> **Disclaimer:** this is an educational prototype in the style of a vacation-rental marketplace. It is not affiliated
> with, endorsed by, or sponsored by Airbnb, Inc. It uses no Airbnb logo, brand assets, photos, code or copy.

![The home page: popular destinations and a grid of stays](docs/images/home-desktop.jpg)

*The home page. Stays shown here are sample data; the layout, destination photos and stay pictures are the real app. See [About the pictures](#about-the-pictures).*

**Contents:** [The story](#the-story-in-one-minute) · [A tour](#a-tour-with-pictures) · [How it works](#how-it-works) · [The AI debate](#the-ai-debate) · [**Run it yourself**](#run-it-yourself) · [Try the interesting parts](#try-the-interesting-parts) · [Tests](#tests) · [Performance](#performance) · [Where the proof is](#where-the-proof-is) · [AI evaluation](#ai-evaluation-what-exists-and-what-does-not) · [Layout](#layout) · [Docs](#documents) · [Team](#team)

---

## The story in one minute

Maya wants two nights in San Jose for two people, under $250 a night, with parking and a kitchen. On a normal rental site she would
open fifty tabs. Here she can type that sentence into an assistant.

Behind that one sentence, a small team of AI agents wakes up. A *parser* turns her words into search requirements. A *matcher*, a *risk
checker* and a *value analyst* each rank the candidate stays on their own, without seeing one another. A *chair* notices where they
disagree and asks pointed questions. A *fairness auditor* is always challenged: did a good stay get ignored, or did a signal Maya never
asked about decide the winner? The agents vote, the chair applies a written rule if they still split, and Maya sees the whole
debate unfold, then a recommendation with its reasons, its risks and the agents that disagreed.

**Nothing the agents say can book anything.** Maya approves, edits or rejects the recommendation. Only an approval can lead to a
booking. When she requests the stay, the request is published to Kafka and a worker writes it to the database, so the website never
waits for slow work. Two guests can race for the same nights and the database lets exactly one of them win. If a worker is killed
mid-message, the message is waiting when it comes back and nothing is booked twice. When the host approves, Maya's screen
updates by itself.

That is the project: **a rental marketplace used to show, with evidence you can re-run, how Kafka, MySQL, MongoDB and Redis fit
together, and how an AI agent team can be made safe, explainable and testable.**

## What is in the box

| For | What you can do |
|---|---|
| **Guests** | Sign up, search and filter, save stays, request a booking, cancel, message hosts, review past stays, see a dashboard of trips and activity, and ask the AI assistant to find a stay. |
| **Hosts** | List and edit properties, manage availability, approve or decline requests, message guests, see a portfolio dashboard (occupancy, price, revenue, funnel, ratings, response time). |
| **The assistant** | A seven-agent debate over Kafka, streamed live to the page, with plan, trace, votes, dissent, a "why not another property?" panel and a human approval step. |
| **Operators** | Platform, AI-debate and trace-explorer dashboards built from real database records, Kafka events and stored debates. |
| **Engineers** | Idempotent consumers, dead-letter topics, an outbox, a database-enforced double-booking guard, cache invalidation, load tests with graphs, and an evidence file for every claim. |

## A tour with pictures

### 1. Explore

Search by place and dates, filter by type, price, capacity, amenities and rating. Results come from a Redis cache that is
invalidated when a listing changes.

<p>
  <img src="docs/images/home-phone.jpg" alt="The home page on a phone" width="260">
</p>

*The same page on a phone (390 px wide). Every page is built and checked at 375, 768 and 1280 px, with an accessibility scan.*

### 2. Ask the assistant and watch the debate

Type a request in plain language. The page shows what was understood, which agents have answered, each opinion, each challenge
and each vote as it happens, not a spinner.

![The assistant page during a debate: what was understood, the agents, round one opinions and round two challenges](docs/images/assistant-debate.png)

### 3. A recommendation you can question

The recommendation card shows the confidence, the reasons, the risks and who disagreed. Measured evidence and the generated
explanation sit in separate boxes. **"Why not another property?"** shows how any other candidate compared: its rank, the factors that
differ, and the smallest change that would have put it first.

![The recommendation card with the Why not another property panel open](docs/images/recommendation-why-not.png)

### 4. Book, and watch the status

The guest approves the recommendation and requests the stay. The request returns at once (`202`), a Kafka worker does the
work, and the status page changes when the host decides.

![The booking status page: waiting for your host, with the price breakdown](docs/images/booking-status.png)

### 5. Dashboards

Guests see their trips, saved stays, messages, reviews and activity. Hosts see occupancy, revenue and a funnel. Operators see the
platform and the AI debates.

![The guest dashboard with upcoming stays, history, saved stays and messages](docs/images/guest-dashboard.png)

*Guest dashboard with sample data.*

![The AI debates dashboard: debate summary and the agent publication timeline](docs/images/ai-dashboard.png)

*AI debates dashboard from stored debates on the local stack. "No evaluation run recorded" is true: see [AI evaluation](#ai-evaluation-what-exists-and-what-does-not).*

---

## How it works

![System architecture: React UI, eight FastAPI services, Kafka, workers and AI agents, MySQL, MongoDB, Redis and Ollama](docs/images/architecture.png)

Three tiers: a **React** client; **FastAPI** services and **Apache Kafka**; **MySQL**, **MongoDB** and **Redis** underneath. The
agents are separate processes that talk **only through Kafka**; a test fails if any agent code calls another agent over HTTP.

| Process | Port | Role |
|---|---|---|
| user-service | 8001 | Guest and host accounts, profiles, login |
| property-service | 8002 | Listings, search (Redis cache-aside), availability, saved properties |
| booking-service | 8003 | Booking requests, approve, decline, cancel; waitlist |
| messaging-service | 8004 | Guest and host conversations |
| review-service | 8005 | Reviews and host replies |
| analytics-service | 8006 | Guest, host, platform and AI dashboards |
| ai-service | 8007 | AI request intake, task status, approvals |
| realtime-gateway | 8008 | WebSocket updates (booking status, messages, presence) |
| booking-worker, relays | | Consume booking events; outbox relays publish events after each commit |
| cache-invalidator, user-counter, rating and facts workers | | Keep the search cache, saved counts and ratings correct from Kafka events |
| agent-parser, matcher, value, risk, auditor, chair, explainer | | The AI debate; ai-recorder and ai-watchdog record steps and close stuck tasks |

Databases and Kafka run in Docker. The services run as ordinary processes from `scripts/run_services.sh`, started the same way the tests start them.

**Ideas worth knowing before you read the code**

1. **A topic is a log, not a queue.** Messages stay for 7 days and each consumer group remembers its own position, so a restarted consumer continues where it stopped.
2. **Partition key = ordering.** Booking events are keyed by `property_id`, AI messages by `trace_id`, so one property's bookings and one debate's messages stay in order and apart from the rest.
3. **Delivery is at least once, so handlers are idempotent.** The same message handled twice makes one reservation.
4. **The database is the final judge.** `calendar_nights` has `PRIMARY KEY (property_id, night)`: no bug in the code can double-book a night.
5. **Transactional outbox.** The event is written in the same transaction as the business change and published afterwards, so nothing is saved but never announced.
6. **Cache-aside with invalidation.** A listing change bumps a per-city version, which makes every old key unreachable; Redis can vanish and search still answers from MySQL.
7. **Every message uses one shared envelope** (`event_type`, `trace_id`, timestamp, `actor_id`, `entity`, `payload`, `idempotency_key`), validated before publishing and after consuming. A malformed message goes to a dead-letter topic with its trace id and reason.

Design notes and rejected alternatives: [docs/architecture.md](docs/architecture.md), [docs/architecture-decisions.md](docs/architecture-decisions.md).
Tables, keys and indexes (with ER diagrams): [docs/database-design.md](docs/database-design.md).

![Database design: key tables with primary keys and relationships, and search latency with and without indexes](docs/images/database.png)

## The AI debate

![Agent architecture: input and caching, the three-round debate, the recommendation and approval, and the Kafka topics](docs/images/agent-flow.png)

* **Input.** A *semantic cache* reuses an earlier model answer only when the new request is at least 0.85 similar **and** the facts the rules read (city, dates, guests, budget, amenities and so on) are identical: changing only the city keeps similarity above the threshold, so similarity alone would be wrong. A small local model (`qwen3:8b`) turns the text into requirements, with a rules fallback when it is slow. The guest's budget, required amenities and minimum rating are hard limits on the candidate pool.
* **Debate.** Matcher, risk and value rank independently (deterministic scoring; the model is used only to parse and to explain). The chair measures disagreement, challenges, collects votes (`KEEP`, `SWITCH`, `ABSTAIN`) and applies a written rule if there is no majority. A missing agent is a recorded `ABSTAIN`, never a hang.
* **Harness.** Every agent runs inside one shared harness: a human-readable plan with a `plan_id`, deadlines, output checks, a reflection step, versioned weights (promoted only by a human), and an `ActionGuard` that makes it impossible for an agent to confirm a booking, change availability or send a message.
* **Human in the loop.** The guest approves, edits or rejects. A booking that comes from an AI task is refused unless an approval exists.
* **Everything is stored and replayable.** One `trace_id` follows the request from the page through every round, vote and the final result. The [qualitative cases](docs/qualitative-cases.md) walk through real debates, including a deadlock and three cases where the fairness auditor changed the outcome.

Topics: `ai.requests`, `debate.round.0`, `debate.round.1`, `debate.round.2`, `ai.results` (three partitions each, keyed by `trace_id`, plus a `.dlq`).

---

## Run it yourself

Developed and tested on macOS. You need:

| Tool | Version |
|---|---|
| Docker Desktop | with **at least 16 GB** of memory (8 GB is tight) |
| Python | 3.12, and [`uv`](https://docs.astral.sh/uv/) |
| Node | 20 or newer |
| [Ollama](https://ollama.com) | optional, for the real AI parser and explanations |

### 1. Get the code and set up

```bash
git clone https://github.com/akankshashuklaWork/airbnb-prototype.git
cd airbnb-prototype
cp .env.example .env            # local development placeholders only; never reuse them anywhere real
make venv                       # Python 3.12 virtualenv and dev dependencies
```

### 2. Start the databases and Kafka

```bash
make up                         # MySQL, MongoDB, Redis, Kafka; waits until healthy
make topics                     # create the 21 topics and 21 dead-letter topics
```

Host ports: MySQL **3307**, Redis **6380**, MongoDB **27017**, Kafka **9092**. Edit `.env` if one is taken.

### 3. (Optional) the local model

Without it the assistant still works: the parser falls back to deterministic rules and says so on the page. With it you get the
language-model parser and the semantic cache.

```bash
ollama pull qwen3:8b            # parses requests and writes explanations
ollama pull nomic-embed-text    # embeddings for the semantic cache
```

Keep Ollama running. On a CPU `qwen3:8b` is slow; with the default 8 s timeout every parse falls back to the rules and the semantic
cache never fires. For a demo with the model, add these to `.env` before step 4:

```bash
SEMANTIC_CACHE=1
PARSER_TIMEOUT_S=150
PARSER_DEADLINE_S=200
```

### 4. Start the services and the web app

```bash
make services-up                # every API, worker, relay and AI agent (about 26 processes)
make services-status            # check they are running
cd frontend && npm install && npm run dev
```

Open **http://localhost:5173**.

### 5. Give it something to show

The database starts empty, so create accounts in the app: **Sign up**, then pick guest or host (`/register/guest`, `/register/host`).
Then add data in one of two ways:

```bash
# A few thousand synthetic listings across eight cities (writes straight into MySQL; remove again with --clean)
.venv/bin/python tests/performance/seed_properties.py --count 2000

# Recommended for the demo: 6 hosts, 8 guests, 32 listings in six California cities with real reviews and ratings,
# and 4 pending booking requests. Needs make services-up. Passwords go to ~/airbnb-prototype-demo-creds.json (mode 600).
# Add SEED_ARGS=--retire-test-listings to soft-delete the "Oracle City" / "E2E loft" rows that test runs leave behind.
# To run it again, set DEMO_PASSWORD to the password in that file; nothing is created twice.
make seed-demo

# Or a small set for the dashboards: a host, a guest, four listings, an upcoming stay, a pending request,
# messages, a review and one assistant request (local development only; the rows stay in the dev databases)
.venv/bin/python scripts/seed_audit_data.py /tmp/creds.json
```

Hosts can also create listings in the app at `/host`. Then try the assistant at `/assistant`.

### 6. Look around, stop, reset

```bash
make services-logs              # follow every log (Ctrl+C leaves them running); logs are in .run/
make services-down              # stop the services gracefully
make down                       # stop Docker, keep the data
make wipe                       # DESTRUCTIVE: stop Docker and delete all data volumes
```

### If something does not work

| Symptom | What to do |
|---|---|
| `make up` is slow or containers restart | Give Docker 16 GB; the first start of Kafka takes a while. |
| A port is in use | Change the port in `.env` (databases) or stop the other program (8001 to 8008, 5173). |
| The assistant says AI parsing was unavailable | Ollama is not running or is too slow; the rules parser answered. Start Ollama and set the three variables above. |
| The assistant or a debate hangs after a load test | Restart the services: `make services-down && make services-up`. The recorder and agents can get stuck behind a backlog. |
| Database tests skip with "MongoDB not reachable: 127.0.0.1:27018" | Export the URL the tests read: `export MONGO_URL=mongodb://127.0.0.1:27017`. |
| Search always says `BYPASS` under heavy load | Redis answered slower than the 50 ms limit and the service skipped it on purpose; see ADR-006. It still answers correctly from MySQL. |

---

## Try the interesting parts

Each of these is a command you can run, and each saves its output under `docs/evidence/`.

| What | How |
|---|---|
| **Two guests race for the same nights** | `.venv/bin/python -m pytest services/property-service/tests/test_availability_mysql.py -k 50_guests -v -s` (50 guests, exactly one wins) |
| **Kill a consumer and bring it back** | `make test-reliability` runs outage, restart, duplicate, malformed event and date conflict against the real broker |
| **Cache hit, miss, price change, Redis down** | `scripts/demo_cache.sh` (add `--redis-down` for the last part) |
| **Three debates at once, no cross-talk** | `cd services/ai-service && ../../.venv/bin/python -m app.harness.debate_check run --debates 3 --contamination` |
| **An agent returns garbage or is late** | start the AI service with `AI_FAULT_INJECTION=1`, then `../../.venv/bin/python -m app.harness.fault_check` from `services/ai-service` |
| **Ask why a property was not recommended** | open any recommendation and press "Why not property-…?", or `GET /ai/tasks/{task_id}/why-not/{property_id}` |
| **Answer a change request live** | [docs/change-impact.md](docs/change-impact.md): pet-friendly filter, cancellation rule, host rating, scoring weights |

## Tests

```bash
make lint                       # ruff
make test                       # unit tests (no Docker needed)
make test-services              # each service's tests (database tests skip if the database is not running)
make test-reliability           # the five reliability tests -> docs/evidence/S9/
cd frontend && npm test         # component and accessibility tests
cd frontend && npm run build    # type-check and production build
```

CI (`.github/workflows/ci.yml`) runs lint, the unit tests, a no-secrets guard, the frontend type-check, build and tests, a
dependency scan, and the service tests against a real MySQL, MongoDB, Redis and Kafka. The frontend also has real-browser checks
in `frontend/e2e/` (headless Chrome at three widths, with axe-core).

## Performance

Measured with Apache JMeter 5.6.3 against 20,127 random listings, on one laptop that also ran the load generator, so read the
numbers as comparisons, not capacity.

![Throughput of the AI request intake in four configurations, and property search at 100 users](docs/images/performance.png)

* **Search at 100 users:** 22.9 requests per second uncached against 277.5 with the Redis cache (about 12 times); p95 8,276 ms down to 425 ms.
* **AI intake at 100 users, one workload run four ways:** the semantic cache gave about 5 times the throughput (0.06 to 0.31 per second) and cut the fastest request from 26.5 s to 1.7 s. More parser or recorder consumers added little, and we say we did not find the new limit.
* **Indexes:** 4 to 9 times faster for the search the UI sends most (city, price, type); neutral or slower for four other query shapes.
* **Booking through Kafka:** accepted at up to 55 per second at 25 users while the worker catches up behind; every accepted request became a reservation, none lost.

Full tables, limits and how to reproduce: [docs/performance-report.md](docs/performance-report.md), [tests/performance/README.md](tests/performance/README.md).

## Where the proof is

Five challenges that every team had to demonstrate, plus the feature that makes the AI safe:

| Challenge | Evidence |
|---|---|
| No double booking under concurrent requests | [docs/evidence/S5/](docs/evidence/S5/) (50-way availability test) and [docs/evidence/S7/](docs/evidence/S7/) (ten simultaneous approvals confirm one) |
| Kafka consumer recovery (outage, restart, duplicate, malformed event) | [docs/evidence/S9/](docs/evidence/S9/) |
| Three concurrent AI debates | [tests/concurrency/test_concurrent_debates_real.py](tests/concurrency/test_concurrent_debates_real.py), [docs/evidence/S14/](docs/evidence/S14/) |
| Redis cache invalidation after a listing change | [docs/evidence/S2/](docs/evidence/S2/) (`us15-*`), [docs/evidence/perf/](docs/evidence/perf/) |
| Agent timeout and partial result | [docs/evidence/S16/](docs/evidence/S16/) |
| An agent can never confirm a booking | `ActionGuard` tests and the approval guard in the booking worker; [docs/architecture.md](docs/architecture.md) 5.1 |

The full requirement-by-requirement status against the professor's brief, with the evidence behind each row, is in
[docs/requirements-traceability.md](docs/requirements-traceability.md).

## AI evaluation: what exists and what does not

The benchmark is 200 fixed properties and 50 requests in five categories ([evaluation/](evaluation/)). The brief asks for two
people to label the top ten for each request before the system is run.

* **Exists:** the dataset, the runner, two label files, the adjudication, three 50-request live runs through all agents made after the adjudication (reflection on, reflection off, and a candidate value-agent version), the scored tables, and all seven [qualitative cases](docs/qualitative-cases.md). The numbers to quote are in [docs/evidence/S16/benchmark-independent-labels-20261206/](docs/evidence/S16/benchmark-independent-labels-20261206/); [docs/evidence/S16/benchmark-final/](docs/evidence/S16/benchmark-final/) is the earlier set, scored against the earlier labels, kept as history.
* **Labels:** two human passes (`PA` and `shrusti`) and an adjudication by `akanksha shukla`, committed before the runs (who made each file and how: [evaluation/labels/README.md](evaluation/labels/README.md)). Not an outside evaluation: all three are team members. PA's rankings are very close to the earlier AI-assisted reviewer A's (8.9 of 10 places shared on average), which fits a careful blind pass and also fits an AI draft; the adjudication's notes mostly share one wording and its relevant sets mostly equal the request's stated limits. **Cases 1 to 3 of the [qualitative cases](docs/qualitative-cases.md) were chosen against the earlier adjudication and are being re-selected.**

Result on the 50 requests (precision@10, recall@10, mean rank of the top choice): the filter-count baseline scores 0.578, 0.932 and 10.2; the full debate with the fairness auditor scores 0.540, 0.889 and 11.7. **The debate does not beat the baseline**: precision is lower in 9 requests, higher in 1 and equal in 40, and the top choice ranks worse in 26 and better in 7. The same was true against the earlier labels (0.492, 0.815, 31.32 for the baseline and 0.476, 0.797, 31.74 for the debate); every number moved with the labels, so the two sets are not comparable as a change in the systems. The earlier diagnosis (chair averages the agents' scores and counts a property an agent did not list as 0, so properties listed by only one agent drop out of the debate's top ten; counting them at the agent's last listed score was tried and did not raise precision) was checked against the 8 requests that were lower then; 8 of the 9 lower now are the same requests, and R-046 is new and not diagnosed. The parser and the data also hide some requirements (a rating preference, trail access, neighborhood) from the agents. The auditor changed no recommendation in the 50, and reflection and the candidate value version changed no precision or recall.

One more honest note: since the guest's limits became hard filters, every property in a pool meets every filter, so the filter-count
baseline and the debate rank the same set. The comparison will say little about the debate until it is judged on suitability.

## About the pictures

The screenshots were taken from the running app. The home page uses sample listings through a stand-in search answer
(`frontend/e2e/readme-screenshots.mjs` regenerates it). The assistant, booking, dashboard and AI-dashboard pictures are crops of the
saved browser runs in [docs/evidence/ui/](docs/evidence/ui/) and [docs/evidence/S12/](docs/evidence/S12/); the guest dashboard and
booking pages use sample data. The diagrams are rendered from the project's presentation. Destination photos are from Wikimedia
Commons and credited in [frontend/public/destinations/CREDITS.md](frontend/public/destinations/CREDITS.md).

## Layout

```
frontend/                 React + Vite web app (pages, design system, real-browser checks in frontend/e2e/)
services/                 one folder per API service (see the table above); ai-service holds the agents and the harness
workers/                  Kafka consumers for properties, reviews and users
shared/event-contracts/   envelope schema, topics.yaml, payloads.yaml, validator (the contract: change by PR only)
shared/platform/          validating producer, resilient consumer, retry, DLQ, idempotency, outbox, step log
databases/mysql|mongodb/  creation scripts (run automatically on first container start)
evaluation/               AI recommendation benchmark, labels and runner
tests/                    unit, integration, concurrency, failure-recovery and performance tests
scripts/                  run_services.sh, seed and demo scripts, reliability runner
docs/                     requirements, design, progress, evidence (docs/evidence/**), images
```

## Documents

| Read | For |
|---|---|
| [docs/project-progress.md](docs/project-progress.md) | What is done, with evidence, slice by slice |
| [docs/requirements-traceability.md](docs/requirements-traceability.md) | Every requirement of the brief and its status |
| [docs/contributions.md](docs/contributions.md) | Owner and pull requests for every slice |
| [docs/architecture.md](docs/architecture.md), [docs/architecture-decisions.md](docs/architecture-decisions.md) | How the system works and why |
| [docs/kafka-event-contracts.md](docs/kafka-event-contracts.md), [docs/api-specification.md](docs/api-specification.md), [docs/database-design.md](docs/database-design.md) | The contracts everyone codes against |
| [docs/requirements.md](docs/requirements.md), [docs/user-stories.md](docs/user-stories.md), [docs/ui-spec.md](docs/ui-spec.md) | Requirements, stories and owners, UI direction |
| [docs/performance-report.md](docs/performance-report.md) | Load tests, cache, index and configuration results |
| [docs/qualitative-cases.md](docs/qualitative-cases.md) | Real debates: auditor cases and a deadlock |
| [docs/change-impact.md](docs/change-impact.md) | Live change requests: what to change, and the command that proves it |
| [docs/extensions-proposal.md](docs/extensions-proposal.md) | The three original extensions: waitlist, "why not this property?", live viewer presence |

## Team

Akanksha Shukla (booking, reliability, platform, load tests) · Kshitija Shinde (AI parsing, matching, debate, benchmark) ·
Pragnaya Priyadarshini (analytics, agent harness, semantic cache) · Pragya Apurva (messaging, reviews, presence, benchmarks) ·
Shrusti Shetty (listings, search, Redis cache). Who built which slice, with pull requests: [docs/contributions.md](docs/contributions.md).

## Rules of the road

Contracts are frozen; no feature is done without evidence; small pull requests from
feature branches; never commit secrets. This README states only what the saved evidence shows; where something is unmeasured, it says so.
