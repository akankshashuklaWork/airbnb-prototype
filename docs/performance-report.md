# Performance report (US-38, REQ-PERF-01 to 08)

Written 2026-11-25. Every number below was measured by a script in `tests/performance/` and the raw files are in
`docs/evidence/perf/` (those arrive with the benchmark pull requests; see "How to reproduce"). Where something could not be
measured honestly, it says so instead of showing a number.

## Setup, and what the numbers are worth

One laptop (macOS 15, 16 logical CPUs, Docker Desktop) ran **everything at once**: the load generator, the service, MySQL 8,
MongoDB, Kafka, and a browser-less client. The search service was one uvicorn worker with no cache (US-15 is not built). Run-to-run noise
on this machine is large (see the Kafka section: the same case varied by 4 times between rounds). Read the numbers as *shapes and
comparisons*, not as capacity claims. Rerun on a quiet machine before quoting any of them.

| Requirement | Status | Where |
|---|---|---|
| PERF-01 search under concurrency | **Measured** | Search, below |
| PERF-02 booking end to end | **Not measurable**: there is no booking-service (US-19) | none |
| PERF-03 AI debate timing | **Partly**: the plumbing only. There are no real agents (US-25 to 28), so agent thinking time is not measured | AI stream, below |
| PERF-04 Kafka scaling | **Measured** (1 vs 3 consumers, and 2 groups) | Kafka, below |
| PERF-05 index impact | **Measured** | Indexes, below |
| PERF-06 failure recovery | **Not re-measured here**: existing evidence is summarised | Recovery, below |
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
average. That poll is the floor of the delay. A real debate adds the agents' own thinking time on top; that is not measured. The
"time to first update" requirement cannot be answered until agents exist.

## Recovery (PERF-06): existing evidence, not re-measured

- Retries and dead letters: `docs/evidence/S0/smoke-20261112T234502Z.json` (a transient failure is retried twice, with 0.5 s and 1 s
  waits, then dead-lettered; 1 duplicate skipped; 3 dead letters with reasons; the producer refused an invalid envelope).
- Outbox: `docs/evidence/S2/us14-*.txt` (a rolled-back change is never published; a restart loses nothing).
- A recorder killed with `kill -9` and restarted: nothing lost or doubled (14 rows, 14 distinct sequence numbers), but it took
  **about a minute** to resume, because Kafka only gives a dead consumer's partitions away after its session times out
  (`docs/evidence/S15/us33-part3-*.txt`).
- No new recovery benchmark was run for this report.

## Where the time goes, and what to try (hypotheses, not tested)

1. **Search** is capped at about 60 to 77 requests per second by the database query (about 50 ms each). Candidates: the cache of
   US-15 for repeated searches; an index that matches the sort order; rewriting the amenity subquery as a join. Each needs its own
   measurement.
2. **The AI stream's delay** is the 0.5 s poll (`ws_poll_seconds`); a smaller value or a push from the recorder would cut the median
   from about 270 ms to nearly the Kafka-plus-database floor. Untested.
3. **A consumer** is bound by one insert and one synchronous commit per message; batching would help throughput. Untested, and it
   changes the delivery guarantee, so it needs a decision first.

**Demo configuration.** For the course demo, one search worker is enough for about 10 simultaneous users (p95 about 215 ms); more users
mean waiting, not errors. Run three event-logger consumers if lag matters. Keep the stream poll at 0.5 s unless the live view feels slow.

## How to reproduce

```
.venv/bin/python tests/performance/seed_properties.py --count 2000        # then start property-service on :8002
.venv/bin/python tests/performance/search_load.py --out docs/evidence/perf/search
.venv/bin/python tests/performance/seed_properties.py --count 20000
.venv/bin/python tests/performance/index_impact.py --out docs/evidence/perf/index
.venv/bin/python tests/performance/seed_properties.py --clean
MONGO_URL=mongodb://127.0.0.1:27018 .venv/bin/python tests/performance/consumer_scaling.py --out docs/evidence/perf/kafka
.venv/bin/python tests/performance/ai_stream_latency.py --out docs/evidence/perf/ai   # needs ai-service and the recorder running
```

See `tests/performance/README.md` and the top of each script for the services each one needs.
