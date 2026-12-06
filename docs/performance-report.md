# Performance report (US-38, REQ-PERF-01 to 08)

First written 2026-11-25; refreshed 2026-11-29 with the cache, no-index, booking and semantic cache runs (marked JMeter or
semantic cache below). Every number below was measured by a script in `tests/performance/` and the raw files are in
`docs/evidence/perf/` (those arrive with the benchmark pull requests; see "How to reproduce"). Where something could not be
measured honestly, it says so instead of showing a number.

## Setup, and what the numbers are worth

One laptop (macOS 15, 16 logical CPUs, Docker Desktop) ran **everything at once**: the load generator, the service, MySQL 8,
MongoDB, Kafka, and a browser-less client. The first search section was measured before the US-15 cache existed (one uvicorn worker, no cache); the refreshed sections run the cache. Run-to-run noise
on this machine is large (see the Kafka section: the same case varied by 4 times between rounds). Read the numbers as *shapes and
comparisons*, not as capacity claims. Rerun on a quiet machine before quoting any of them.

| Requirement | Status | Where |
|---|---|---|
| PERF-01 search under concurrency | **Measured**, again with JMeter on 20,000 listings, with and without the cache and indexes | Search, below |
| PERF-02 booking end to end | **Measured**: per-request time from the API through Kafka to the database row, plus accepted rate and catch-up. No synchronous baseline exists to compare with | Booking, below |
| PERF-03 AI debate timing | **Partly**: the plumbing only (measured before the agents existed). Agent thinking time is not measured here | AI stream, below |
| PERF-04 Kafka scaling | **Measured** (1 vs 3 consumers, and 2 groups) | Kafka, below |
| PERF-05 index impact | **Measured** | Indexes, below |
| PERF-06 failure recovery | Re-measured 2026-12-06: retry 1.54 s then dead letter, 120 of 120 after a SIGKILL, recovery 16.5 to 17.1 s | Recovery, below |
| PERF-07 WebSocket notification latency | **Partly**: the AI stream only. The realtime gateway (US-23) does not exist | AI stream, below |
| PERF-08 this report | done | |

## Search under concurrency (PERF-01)

`POST /properties/search`, 2,000 synthetic listings (8 cities, about a third with blocked dates), a fixed mix of five different
searches, closed loop (no pause between requests), 15 s per level, no request failed at any level.

| Users | Requests/s | p50 ms | p95 ms | p99 ms |
|---:|---:|---:|---:|---:|
| 1 | 15.9 | 52 | 123 | 170 |
| 5 | 59.4 | 74 | 150 | 200 |
| 10 | 76.7 | 115 | 216 | 270 |
| 25 | 76.7 | 283 | 576 | 836 |
| 50 | 60.8 | 765 | 1,239 | 1,309 |
| 100 | 51.7 | 1,945 | 2,424 | 2,764 |

Graphs: `docs/evidence/perf/search/throughput.svg`, `latency.svg`. I ran the whole test three times; the throughput ceiling was
60 to 77 requests per second every time.

**What it shows.** Throughput stops growing at about 5 to 10 users and then *falls*; after that every extra user only adds waiting
(latency grows about linearly with users, as it must when the system is saturated). A single request takes about 50 ms, and almost
all of that is the database query: per search alone, the client waited 43 to 64 ms and the service reported 37 to 58 ms for the query
(`search_workloads.csv`).

## Search with the cache and without the indexes, JMeter (REQ-CACHE-04/05, PERF-01 refresh)

Run on 2026-11-29 through `tests/performance/cache_compare.py` with Apache JMeter 5.6.3 in command-line mode. 20,000 synthetic
listings (20,1xx public), the same five search bodies as above, 30 s per level, a 60 s request timeout, three property-service
processes on one database (one uvicorn worker each): **uncached** (Redis off), **no-index** (`SEARCH_IGNORE_INDEXES=1`) and
**cached** (Redis, its own database). The runner checks that every mode returns identical results over an identical catalog;
pass 2 passed those checks. The laptop also ran Docker, MySQL, Kafka and other containers, so read the numbers as comparisons.

Pass 2 (requests per second, p95 in ms):

| Users | Uncached | No-index | Cached | Cached p95 | Uncached p95 |
|---:|---:|---:|---:|---:|---:|
| 1 | 7.5 | 8.3 | 172 | 6 | 322 |
| 5 | 19.6 | 26.7 | 268 | 22 | 544 |
| 25 | 22.3 | 30.6 | 291 | 111 | 2,704 |
| 50 | 19.2 | 29.4 | 255 | 234 | 5,930 |
| 100 | 22.9 | 28.0 | 278 | 425 | 8,276 |

- **The cache** gave 12 to 23 times the throughput and a p95 19 to 54 times lower (`metadata.json`, `comparison`). Hit ratio was
  at or near 100%.
- **Uncached search stops growing at about 20 requests per second** from 5 users on; more users only add waiting (p50 3 s at 100).
- **The indexes did not help this mix.** No-index was 1.1 to 1.5 times *faster* in pass 2 (and slower at 5 and 25 users in pass 1).
  This agrees with the Indexes section: they help one selective query and not the rest.
- **Pass 1 differs.** Uncached ran at 4 to 17 requests per second (1 user: 4.1 here against 7.5 in pass 2), so single numbers move by
  almost 2 times between passes. Pass 1 also had the cached mode fall back to MySQL (BYPASS) for 17 requests at 1 user and 176 at
  100 users: the Redis call limit is 50 ms (ADR-006), a loaded laptop exceeded it, and the service skipped Redis for 5 s and still
  answered correctly. The runner counts BYPASS as a failure, so pass 1 exited with an error and carries no speedup claim. Pass 2
  used `REDIS_TIMEOUT_SECONDS=0.25` for the cached service and had no fallbacks.

Evidence: `docs/evidence/perf/jmeter-20261129/search-pass1` and `search-pass2` (`summary.csv`, `metadata.json`, graphs). The
JMeter HTML dashboards for the 100-user runs of pass 2 are in `docs/evidence/perf/jmeter-20261129/dashboards/` (`jmeter -g results.jtl -o dashboard`);
the other levels' dashboards and the per-request files stay on the machine that ran them.

## Booking requests through Kafka (PERF-02 in part)

`POST /bookings/request` with a unique `Idempotency-Key` and random dates, JMeter plan `jmeter/booking_request_load.jmx` driven by
`tests/performance/booking_load.py`: 30 s per level against the 20,000 seeded listings, then it waits for the booking worker to create
every reservation and counts them.

| Users | Accepted (202) per second | p95 ms | Reservations created | Worker catch-up after the load ended |
|---:|---:|---:|---:|---:|
| 1 | 13.9 | 89 | 400 of 400 | 41 s |
| 5 | 39.7 | 161 | 1,162 of 1,162 | 161 s |
| 25 | 55.1 | 577 | 1,630 of 1,630 | 258 s |

- The API only validates and publishes `booking.requested`, so it answers at up to 55 per second while the worker, which writes
  each reservation, creates only about 5 to 10 per second. The difference waits in Kafka and nothing is lost: every accepted request
  became a reservation row.
- **Rejected messages: none from these runs.** `booking.requested.dlq` holds 129 messages, all created before the runs (18 on
  24 November, 111 on 29 November at 18:50). About 9% of the reservations were `REJECTED` (301 of 3,249): the booking rules refusing
  nights that are not available, which is a business outcome, not a failed message.
- **End to end per request** (the API's saved-request time to the worker's reservation insert, from the database rows):

  | Offered load | p50 | p95 | p99 | Requests |
  |---|---:|---:|---:|---:|
  | 1 user, 1 request per second | 0.16 s | 0.25 s | 0.29 s | 26 |
  | 1 user, about 2.6 per second | 0.17 s | 0.25 s | 0.26 s | 74 |
  | 1 user, no pause (13.9 per second) | 25.5 s | 40.4 s | 42.0 s | 400 |
  | 5 users, no pause | 89.6 s | 154 s | 160 s | 1,162 |
  | 25 users, no pause | 130 s | 247 s | 256 s | 1,630 |

  Below the worker's capacity a booking is a reservation row in about a sixth of a second. Above it (the no-pause rows) the time
  is the wait in the queue, not the work: it grows with the backlog. The worker is the bottleneck, so more booking throughput
  means more partitions and workers, which was not tested.
- Not measured: a version of the booking path without Kafka. None exists, so "with against without Kafka" cannot be stated.

Evidence: `docs/evidence/perf/jmeter-20261129/booking/` (`booking_summary.csv`, the paced runs, and the per-request delays of the
backlog runs).

## Indexes (PERF-05)

The same five queries straight on MySQL, 20,185 rows, with the table's search indexes and with `IGNORE INDEX` on them (the table is
unchanged); 100 runs each, p50 in ms, two complete runs:

| Query | With indexes (run 1 / run 2) | Without (run 1 / run 2) |
|---|---:|---:|
| 1 city | 22.8 / 20.6 | 17.7 / 18.0 |
| 2 city + price + type | **4.3 / 1.8** | 18.6 / 16.8 |
| 3 city + dates + guests | 28.0 / 25.1 | 31.0 / 20.8 |
| 4 two amenities + rating | 165 / 172 | 94 / 115 |
| 5 no filter | 55.8 / 66.0 | 20.6 / 19.9 |

The indexes pay off for exactly one shape, a selective filter on city, price and type (4 to 9 times faster). For the others they are
neutral or **slower**. The plans (`index_explain.txt`) show why: with no selective filter, MySQL walks about 20,000 entries through
the secondary index and fetches each row by key, which costs more than reading the table in order; and the index does not match the
sort (`rating DESC, nightly_price`), so every query still sorts all its matches before taking 20. Query 4 is dominated by a
per-row subquery that counts amenities. These are explanations read from the plans; I did not try a different index or rewrite, so
nothing here is a tested fix.

## Kafka consumer scaling (PERF-04)

3,000 messages in a fresh 3-partition topic, drained by the event logger's real writer (one MongoDB insert and one synchronous offset
commit per message). Five rounds, the three cases taking turns in each round. Messages per second, after the first message:

| Round | 1 consumer | 3 consumers, one group | 2 groups, 1 consumer each |
|---:|---:|---:|---:|
| 1 | 182 | 613 | 266 |
| 2 | 235 | 1,304 | 239 |
| 3 | 377 | 1,430 | 687 |
| 4 | 788 | 683 | 732 |
| 5 | 841 | 1,966 | 732 |
| median | 377 | 1,304 | 687 |

Three consumers were faster than one in four of five rounds (about 2 to 6 times) and not faster in round 4. The same case varied by
4 times from round 1 to round 5 (it kept getting faster as the machine warmed up), so the median ratio of about 3.5 times is a rough
figure. Two groups of one consumer each should each match a single consumer, since groups are independent; their medians (687)
and the single consumer's (377) differ only because of that drift. Each message costs one insert plus one synchronous commit, so
a single consumer is bound by round trips, not by Kafka.

## AI stream (PERF-03 partly, PERF-07 for the AI stream)

A stand-in agent (a script) answers every 0.3 s; there are no real agents, so this is the plumbing alone: Kafka, then the recorder,
then MongoDB, then the stream's poll, then the WebSocket to the client. Ten full debates, and 100 single messages 100 ms apart:

| Step (median of 10 debates) | after the request | publish to browser |
|---|---:|---:|
| first agent opinion | 523 ms | 204 ms |
| first challenge | 1,532 ms | 301 ms |
| verdict | 2,036 ms | 501 ms |

100 single messages, publish to browser: **p50 270 ms, p95 486 ms, max 510 ms, min 12 ms.**

The latencies spread evenly between 0 and 0.5 s: the stream looks for new messages every 0.5 s, so a message waits half of that on
average. That poll is the floor of the delay. The real agents are measured in the next section.

## AI debate on the real agents (PERF-03, 2026-12-05)

`tests/performance/ai_debate_real_timing.py`: 10 real debates, one at a time, 2 s apart, each a dated San Jose request
("A stay in San Jose for 2 guests from <date> to <date + 2>, under $<200 to 250> a night, with parking and a kitchen,
rating 4.5+", dates a week apart). The script posts `/ai/requests`, listens on the task's WebSocket like the browser does,
and reads each message's creation time from the envelope. Every agent ran as its own process (`make services-up`), with
Ollama serving `qwen3:8b`, service defaults (`PARSER_TIMEOUT_S=8`, `EXPLAINER_TIMEOUT_S=20`, semantic cache off), on one
laptop (Intel i9-9880H, 16 GB) that also ran Docker, Kafka, MySQL, MongoDB, Redis and the frontend.

| Stage, seconds after the request (10 debates) | median | p95 | min | max |
|---|---:|---:|---:|---:|
| first agent opinion (first update) | 8.12 | 8.21 | 8.10 | 8.21 |
| first challenge | 8.24 | 8.35 | 8.21 | 8.35 |
| verdict (`ai.results.final`) | 8.86 | 9.22 | 8.65 | 9.22 |
| plain-language explanation | 28.90 | 29.26 | 28.67 | 29.26 |

WebSocket delivery, from a message's creation to its arrival at the client, over the 180 live messages of the 10 debates:
**median 370 ms, p95 524 ms, max 534 ms, min 16 ms** (10 messages that arrived as replay on connect are left out).

What the numbers say:
- **The first update is the parser's deadline, not the debate.** In all 10 debates the model answered too late and the parser
  used its rules ("AI parsing was unavailable"), so the first 8.1 s is the 8 s `PARSER_TIMEOUT_S` plus about 0.1 s. A 5-token
  answer from `qwen3:8b` alone took 5.0 s on this laptop. `model-fallback-check.txt` records the fallback for all 10.
- **The debate itself is fast**: from the first opinion to the verdict takes about 0.75 s (median), challenge and votes included.
- **The explanation is the explainer's deadline**: all 10 used the template after the 20 s `EXPLAINER_TIMEOUT_S`, so it arrives
  about 20 s after the verdict. The guest can approve before it arrives.
- **WebSocket delivery is the 0.5 s poll** (`ws_poll_seconds`), as with the stand-in agents above: messages wait 0 to 0.5 s
  for the next poll. Round 0 opinions wait longest (median 518 ms) because the first poll after a long quiet parse comes up to
  0.5 s later; the explanation arrives alone and waits least (180 ms).
- With the demo settings below (`PARSER_TIMEOUT_S=150`) the parser would use the model and the first update would take the model's
  14 to 22 s instead; not measured here.

Evidence: `docs/evidence/perf/ai-debate-real-20261205/` (`real_debate_timing.json`, `debate_stages.csv` with the 10 trace IDs,
`websocket_delivery.csv`, `debate_stages.svg`, `model-fallback-check.txt`).

## Semantic cache for the parser's model call (US-38 follow-up)

`tests/performance/semantic_cache_bench.py`, 2026-11-29, on the real local models: `qwen3:8b` parses, `nomic-embed-text` embeds,
entries live in a real MongoDB (`semantic_cache`). A request reuses a stored model answer only if its embedding is at least 0.85
similar AND the facts the rules read from the text (city, dates, guests, budget, rating, amenities, types, preferences) are identical.
Four phases against an empty cache, 40 requests in all:

| Phase | Requests | Hits | Mean ms per hit | Mean ms per model call |
|---|---:|---:|---:|---:|
| cold (first sight of 8 requests) | 8 | 0 | n/a | 22,355 |
| repeated (the same 8 again) | 8 | 8 | 157 | n/a |
| reworded (16, facts kept) | 16 | 14 (87.5%) | 135 | 13,976 |
| changed city (same wording, 8) | 8 | **0** | n/a | 16,141 |

- **Model calls: 40 without the cache, 18 with it (22 avoided, 55%).** The cache saved about 482 s of model time on this machine; a hit
  costs about 0.15 s (one embedding call and one Mongo read) against 14 to 22 s for a model call. No cache errors; the Mongo store
  worked against a real database.
- **The facts check is what keeps it correct.** Changing only the city kept the embedding similarity at **0.86 to 0.92**, above the 0.85
  threshold, so similarity alone would have returned another city's answer for all 8. The facts check turned all 8 into misses.
  Rewordings scored 0.94 to 0.99. The threshold does not separate these cases; the facts check does.
- **Two rewordings missed** ("a peaceful cabin", "Seattle cabin, quiet"): the rules read the preference `quiet` from one wording and
  not the other, so the facts differed. The cache errs toward calling the model.
- **Limits.** Rewordings were written by us to keep dates in the form the rules read (`from X to Y`), prices as `under $N`, and the
  same property-type word; "check in X, check out Y" or "flat" would change the facts and miss. Cold and changed-city timings vary
  with the model's load time (the first call also loads the model). Only the parser's call is cached. The run used 8 base requests,
  so the hit rates are illustrative, not a traffic estimate. The threshold is not tuned.

Evidence: `docs/evidence/perf/semantic-cache-20261129/` (`summary.json`, `requests.csv`).

## Throughput by configuration: B, B+S, B+S+K, B+S+K+Other (slide 5)

![Throughput of the AI request intake](evidence/perf/four-bar-20261130.svg)

**One workload, four configurations, JMeter at 100 users.** `jmeter/ai_intake_load.jmx`, run by `tests/performance/ai_intake_compare.py`: each of 100
users sends `POST /ai/requests` and then polls `GET /ai/tasks/{id}` once a second until the parser stage (parse plus property pool) ends, then
starts the next request. 10 s ramp-up, 300 s per configuration, 20,000 listings, 24 request texts in rotation (8 distinct requests and 16
rewordings of them), one laptop (16 CPUs, Docker with 8 GB) running the load generator, services, Kafka, databases and Ollama (`qwen3:8b`). The
semantic cache was warmed once with the 8 distinct requests. Throughput is completed round trips per second; a request still waiting when the
window closes is not counted.

| Config | What is switched on | Completed | Per second | Avg s | Median s | p95 s |
|---|---|---:|---:|---:|---:|---:|
| B | one parser consumer, no cache | 17 | 0.06 | 152 | 155 | 284 |
| B+S | semantic cache on the parser | 90 | 0.31 | 162 | 195 | 278 |
| B+S+K | three parser consumers in one Kafka consumer group | 97 | 0.34 | 107 | 78 | 278 |
| B+S+K+Other | three recorder consumers (the status writer) in one group | 57 | 0.20 | 137 | 123 | 280 |
| (tried, not a bar) | B+S+K plus Redis on the property search | 53 | 0.18 | 206 | 202 | 289 |

- **The semantic cache is the one optimization that paid off here: about 5 times the throughput of the baseline** (0.06 to 0.31 per second). The window
  needed 2 model calls; every other request was a cache hit. The fastest request fell from 26.5 s to 1.7 s.
- **The next two did not add to it.** Three parser consumers gave 0.34 (about 9% more, within run-to-run noise), and three recorder consumers gave
  0.20. Redis on the property search, tried first as the other optimization, gave 0.18. We kept it in the table because a result that did not help
  is still a result.
- **Why they did not help: the limit moved, and we did not find it.** After the cache the parser is mostly idle (median 0.3 s per message), so more parser
  consumers had nothing to speed up; more recorders and a cached property search did not lift the rate either. Candidates we did not test: the
  MongoDB writes for task status and property pools, the polling load of 100 users on the AI service, and the debate agents sharing the laptop.
- **Read the averages with care.** In a closed test the average counts only requests that finished inside the window, so the baseline's 152 s hides 83
  requests that were still waiting; throughput is the comparable number. The fastest request (26.5 s baseline, 1.7 to 2.4 s with the cache) is the uncontended cost.
- **Limits.** Each configuration ran once, and the baseline completed only 17 requests. The debate agents were running during every run and were
  stuck behind a backlog by the end (restarting them fixed the debate), so a rerun with them stopped might change the K and Other bars. The
  configurations ran in three invocations of the same script (B, then B+S with B+S+K and the Redis try, then B+S+K+Other). The workload stops at
  the parser stage: the debate itself is not part of this comparison.
- **Settings that matter for a demo.** With the shipped defaults (model timeout 8 s, harness deadline 20 s, task timeout 60 s) `qwen3:8b` on a CPU
  times out, every parse falls back to the rules, and the semantic cache is never used. The runs set `PARSER_TIMEOUT_S=150`, `PARSER_DEADLINE_S=200`
  and a task timeout of 900 s for every configuration.

Evidence: `docs/evidence/perf/four-configs-20261130/` (`ai_intake_summary.csv`, `metadata.json`, and the JMeter dashboards of the four
configurations; the Redis try is in the summary only).

### Why B+S+K+Other is slower (diagnosis, 2026-11-30)

A rerun of B+S+K+Other with a monitor (`tests/performance/diag_monitor.py`) gave 57 finished again (0.21 per second). The
recorders' Kafka lag stayed at 0 in every sample, so the recorders were never the limit; MongoDB was busy with polling but not
saturated; stopping the debate agents did not help (30 finished). In the parser logs most messages take under a second, but
about 16 per run take 30 to 151 s: a cache miss waits for the CPU-only model until the 150 s timeout these runs set, then falls
back to the rules. With 3 parser consumers handling one message each, a few such misses hold the consumers for most of the
window, and the hits queue behind them. This is a reading of the logs from single runs on a laptop that was on battery, not a
proof. The next test is the fast-fallback configuration (BSKF: an 8 s parser timeout after the cache is warmed) against
B+S+K, run on power with the lid open. Evidence and limits: `docs/evidence/perf/diagnosis-20261130/`.

## Model routing and cost: an estimate, not a measurement

Routing was not built. This is arithmetic on the measurements above plus **one assumption we have not checked: a small model costs
one tenth of the large one per call.**

| Case (the 40 requests of the benchmark) | Large-model calls | Estimated cost, large call = 1 |
|---|---:|---:|
| no cache | 40 | 40 |
| semantic cache | 18 | 18 (55% less) |
| semantic cache, and the 18 misses sent to a small model | 0 | 1.8 (96% less) |

The last row also assumes the small model parses these requests as well as the large one, which was not tested. A local model has no
per-call price here, so these are relative units, not dollars.

**One request through the real agents (2026-11-30, a single probe).** Superseded by the 10-debate run in "AI debate on the real
agents" above.

## Recovery (PERF-06): measured 2026-12-06

Real Kafka, MySQL 8, a property-service process and a booking-worker process killed with SIGKILL; three runs of the kill test, one run
of each other test, all on `main` at 50eb86c (`docs/evidence/S9/recovery-measurement-20261206/`).

| Measure | Result |
|---|---|
| Retry duration (property-service down) | 3 attempts in 1.54 s (waits about 0.4 s and 1.1 s), then dead-lettered with the reason; the same request replayed after the service came back was processed on the first attempt (82 ms) |
| Duplicate prevention | A message delivered twice gave 1 reservation; the second delivery was logged `DUPLICATE_SKIPPED` (8 ms). After a crash following the database write, the restarted worker skipped the saved row once and committed the offset |
| Dead letters | 2 for 2 malformed messages (with the reason), and the valid message after them was saved; 0 in the three kill runs |
| Consistency after a SIGKILL | 120 requests: 120 reservations, 120 history rows, 120 outbox rows, 120 processed-event rows, lag 0, in all three runs |
| Recovery time after the kill | 17.1 s, 17.1 s, 16.5 s with a 10 s session timeout; the 2026-11-27 run with Kafka's 45 s default took 52 s |

Limits: one laptop and one broker; the crash is a killed process, not a power cut or a broker failure; the retry settings are the
platform defaults and no others were tried; nobody else has re-run it. Earlier evidence still stands: the recorder killed and restarted
(`docs/evidence/S15/us33-part3-*.txt`, which took about a minute to resume) and the outbox (`docs/evidence/S2/us14-*.txt`).

## Where the time goes, and what to try (hypotheses, not tested)

1. **Search** is capped at about 60 to 77 requests per second by the database query (about 50 ms each) on the 2,000-listing set and
   at about 20 on 20,000 listings. The US-15 cache lifted it to about 250 to 290 (see the JMeter section). Still untested: an index
   that matches the sort order, and rewriting the amenity subquery as a join.
2. **The AI stream's delay** is the 0.5 s poll (`ws_poll_seconds`); a smaller value or a push from the recorder would cut the median
   from about 270 ms to nearly the Kafka-plus-database floor. Untested.
3. **A consumer** is bound by one insert and one synchronous commit per message; batching would help throughput. Untested, and it
   changes the delivery guarantee, so it needs a decision first.

**Demo configuration, and why.**
- **Search:** one property-service worker with the Redis cache on and `REDIS_TIMEOUT_SECONDS=0.25`. The cache gave 12 to 23 times the
  throughput and kept p95 under 0.5 s up to 100 users, where uncached search took 8 s. The default 50 ms Redis limit made a loaded
  laptop skip the cache (BYPASS) in the first pass; 250 ms had no fallbacks. The indexes stay on: no-index was not slower on our mix, but
  the selective city, price and type search, the one the UI sends most, ran 4 to 9 times faster with them.
- **AI parser:** `SEMANTIC_CACHE=1`, with `PARSER_TIMEOUT_S=150` and `PARSER_DEADLINE_S=200` (the defaults of 8 s and 20 s make `qwen3:8b` on a
  CPU time out, so the cache never fires). A repeated or reworded request costs about 0.15 s instead of 14 to 22 s, and the facts check kept a
  changed city from ever hitting. Keep Ollama's models loaded. Restart the recorder and the agents after any heavy load test: they can get stuck.
- **Booking:** the Kafka path with one booking worker. At the demo's pace a reservation appears in about 0.2 s; at more than about
  10 requests per second the worker falls behind and requests wait, with none lost.
- **Streams and consumers:** keep the stream poll at 0.5 s unless the live view feels slow. Run three event-logger consumers if lag matters.

## How to reproduce

```
.venv/bin/python tests/performance/cache_compare.py --driver jmeter --base http://127.0.0.1:8012 --cached-base http://127.0.0.1:8013 --noindex-base http://127.0.0.1:8014 --check-in 2026-12-11 --users 1,5,25,50,100 --seconds 30 --timeout 60 ...   # see tests/performance/README.md
.venv/bin/python tests/performance/booking_load.py --users 1,5,25 --seconds 30 --out <folder>   # then --clean
.venv/bin/python tests/performance/semantic_cache_bench.py --out <folder> --mongo
.venv/bin/python tests/performance/ai_intake_compare.py --users 100 --seconds 300 --out <folder>
.venv/bin/python tests/performance/four_bar_chart.py --summary <ai_intake_summary.csv> --out <chart.svg>
.venv/bin/python tests/performance/seed_properties.py --count 2000        # then start property-service on :8002
.venv/bin/python tests/performance/search_load.py --out docs/evidence/perf/search
.venv/bin/python tests/performance/seed_properties.py --count 20000
.venv/bin/python tests/performance/index_impact.py --out docs/evidence/perf/index
.venv/bin/python tests/performance/seed_properties.py --clean
MONGO_URL=mongodb://127.0.0.1:27018 .venv/bin/python tests/performance/consumer_scaling.py --out docs/evidence/perf/kafka
.venv/bin/python tests/performance/ai_stream_latency.py --out docs/evidence/perf/ai   # needs ai-service and the recorder running
.venv/bin/python tests/performance/ai_debate_real_timing.py --out <folder>   # needs make services-up (all agents) and Ollama
```

See `tests/performance/README.md` and the top of each script for the services each one needs.
