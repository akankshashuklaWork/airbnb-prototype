# Performance tests

Scripts measure the running system. Historical results remain in `docs/evidence/perf/` and
`docs/performance-report.md`. Write full run output (per-request CSVs are large) outside the repository, for example
`~/code/agent_outputs/airbnb-performance/`, and commit the small summary (`summary.csv`, `metadata.json`, the graphs) under
`docs/evidence/<slice>/` so results can be checked later. Load tests are not part of `make test` or CI.

## Load tool: Apache JMeter (decided 2026-11-29)

The team uses **Apache JMeter** as the load generator for the search measurements (R-9.0). The test plan is
`tests/performance/jmeter/search_load.jmx`: a thread group of N users, each looping over the five search bodies with no
think time for a fixed duration, with an HTTP defaults element, a status-200 assertion and a Groovy post-processor
(`jmeter/validate_search.groovy`) that fails a sample unless the answer is well formed, `X-Cache` agrees with `meta.cache`,
and the cache/strategy pair matches the mode under test (uncached, no-index or cached). It records `cache`, `strategy`
and a digest of the answer in the results file, so the runner can prove every response to one search was identical.

Needs JMeter 5.6+ and a JDK 17 or newer. On macOS: `brew install jmeter openjdk@21`. `/usr/bin/java` on a Mac is
only a stub; `cache_compare.py` looks for the Homebrew JDK itself, or set `JAVA_HOME`.

`cache_compare.py` below drives JMeter by default (`--driver jmeter`; `--jmeter PATH` if it is not on `PATH`). It writes a
properties file per run, starts `jmeter -n`, converts the results file (`*-results.jtl`) to the same per-request CSV, and
keeps everything else the same: the preflight equality checks across modes, the dataset fingerprint, CPU and RSS of the
service process, the summary, the graphs and the comparison. `--driver locust` runs the earlier Locust runner on the
same bodies and checks; it is kept for comparison and is no longer the default.

Run the plan directly, or open it in the JMeter GUI to edit it:

```bash
jmeter -n -t tests/performance/jmeter/search_load.jmx -q run.properties -l results.jtl -j jmeter.log
jmeter -g results.jtl -o html-report        # JMeter's own HTML dashboard from a results file
```

Differences from Locust to keep in mind when reading numbers: JMeter reports whole milliseconds (so sub-millisecond
cached latencies show as 1 or 2 ms), it counts a request from the moment it starts sending, and a JMeter run spends
a few seconds starting up outside the measured window. On the same
data (the reviewer's JMeter run is in `docs/evidence/S4/us16-jmeter/`, the earlier Locust run in `docs/evidence/S4/us16/`) the two
tools agreed on the shape (cached several times faster, no-index close to indexed) but not on exact figures, so do not
mix them in one table.
`tests/integration/test_jmeter_plan.py` tests the plan and the validator against a local fake server (no database).

## Comparable search measurements (REQ-CACHE-04/05, REQ-PERF-01)

`cache_compare.py` runs the five existing HTTP search patterns through JMeter (or Locust with `--driver locust`). Every user cycles through
city; city/price/type; city/dates/guests; amenities/rating; and page 3 without a delay between requests.
The check-in date is mandatory and fixed across modes. Completed request counts per pattern are saved
because a time-bounded run can end partway through a cycle. Warm-up requests are outside the load sample.

Install JMeter (above) and `requirements-dev.txt` (`psutil` is used for CPU and RSS), identify the service PID, then run a bounded read-only baseline:

```bash
python tests/performance/cache_compare.py \
  --base http://127.0.0.1:8002 --check-in 2026-12-11 \
  --users 1,5 --seconds 10 --pid 12345 \
  --service-config 'one uvicorn worker; MySQL local Docker; REDIS_URL empty (cache disabled)' \
  --colocation same-machine --out "$HOME/code/agent_outputs/airbnb-performance/baseline"
```

Replace the PID and use a future date. `--pid` identifies the service process, not the load generator.
CPU is sampled with `psutil.Process.cpu_percent()` every 0.5 seconds; the initial meaningless sample
is discarded. 100% means one logical CPU, so multithreaded processes may exceed it. Memory is resident
set size in bytes. These samples cover the Locust subprocess lifetime, including startup/shutdown,
and only the specified process: they exclude child workers, MySQL, Redis, Docker overhead and the client.
For multiple workers or remote/container-only services, collect those separately and do not present
one worker as whole-system resource use. Missing/failed sampling remains unavailable, never zero.

The runner saves per-request CSV (latency, status, cache, strategy, errors), per-process resource CSV,
Locust logs, a summary CSV, latency/throughput SVG graphs and `metadata.json`. Summary latency includes
failed requests and uses nearest-rank p50/p95/p99; throughput is completed requests divided by Locust's
test interval, including ramp-up and draining. Hit ratio is valid HIT / (HIT + MISS); all-BYPASS means
unavailable, not 0%. Metadata includes machine, source revision/dirty state, exact bodies, endpoint,
service configuration, actual workload counts and a SHA-256 fingerprint of every public ACTIVE search row.
This fingerprint describes the public search dataset, not a database backup or hidden/inactive records.
The dated workload also verifies availability results. Avoid concurrent listing/availability changes.

For an actual comparison, add `--cached-base http://127.0.0.1:PORT --cached-pid PID` using a separately
configured cache-enabled service on the same dataset. The uncached endpoint must prove
`BYPASS/mysql_indexed`; cache-enabled requests must prove MISS or `HIT/cached`. A MISS accepts either contracted strategy label (US-15 uses `cached` for the cache path even on a miss), and
warm-up plus measured load must observe HIT. `X-Cache` must agree with the response metadata. Each
response is compared with the uncached result, ignoring only the request trace and cache/timing metadata.
Catalog snapshots before/after each mode must match. Errors fail the run and suppress speedup claims.
No public cache-bypass parameter is invented, and no Redis keys are cleared. If preflight observes MISS,
its latency is recorded separately as a cold observation; an already warm cache has no cold measurement.
Use a dedicated, freshly initialized cache deployment when cold-cache measurements are needed.

US-15 cache part 1 is now merged. Start two property-service processes on the same database: set `REDIS_URL=""` on the uncached one and a dedicated Redis URL on the cached one. Passing a BYPASS-only endpoint as `--cached-base` exits nonzero with
`blocked_on_us15`, retains the raw uncached baseline, and writes no cached speedup. An uncached-only
run succeeds as `uncached_baseline_only`, with cache/invalidation measurements unavailable.

Optional `--invalidation` uses `PERF_HOST_TOKEN` from the environment, never from output metadata.
Use a dedicated test host and isolated stack. It creates a uniquely named property, measures a price
update and an availability block followed by a fresh MISS and subsequent HIT, then unblocks/deletes
only that property. Existing property IDs are never accepted. The measurements distinguish update HTTP
latency, update-to-fresh-result latency, next-MISS latency and subsequent-HIT latency. These are not
Redis INCR timings. Missing capability or failed freshness validation is unavailable with a reason.
Redis-down/recovery and direct Redis-operation timings require a separate isolated experiment.

Unit checks: `python -m pytest -p no:cacheprovider tests/unit/test_cache_compare.py`.
The underlying APIs are documented in [Locust event hooks](https://docs.locust.io/en/stable/extending-locust.html)
and [psutil process sampling](https://psutil.io/api/).

## Search under load (REQ-PERF-01)

```
make up                                                           # MySQL (and the rest of the stack)
.venv/bin/python tests/performance/seed_properties.py --count 2000 # synthetic listings, host `host-perf`
PYTHONPATH=shared/event-contracts/src:shared/platform/src:shared/api-contract/src \
  .venv/bin/uvicorn app.main:create_property_app --factory --port 8002 --app-dir services/property-service
.venv/bin/python tests/performance/search_load.py --out "$HOME/code/agent_outputs/airbnb-performance/search"
.venv/bin/python tests/performance/seed_properties.py --clean      # remove the synthetic listings
```

`search_load.py` runs 1, 5, 10, 25, 50 and 100 virtual users for 15 s each (`--users`, `--seconds`), then times each of the
five searches alone. Output: `search_load.csv`, `search_workloads.csv`, `search_load.json` (machine, data size, workload),
`throughput.svg`, `latency.svg`. The graphs are plain SVG written by `svgchart.py`, so nothing needs installing.

Limits to keep in mind when reading the numbers: the load generator and the service share one machine; the service is one
uvicorn worker; MySQL runs in Docker on the same machine; these measurements predate the US-15 cache implementation.
This older script is a threaded load generator, not Locust. Its seed/cleanup commands mutate fixed
`host-perf` fixtures: use an isolated stack and never run cleanup against shared user inventory.

## What the search indexes are worth (REQ-PERF-05)

```
.venv/bin/python tests/performance/seed_properties.py --count 20000   # a bigger table shows more
.venv/bin/python tests/performance/index_impact.py --out "$HOME/code/agent_outputs/airbnb-performance/index"
```

Runs the same five search queries straight on MySQL with the indexes and with `IGNORE INDEX` on the three search indexes (the
table is not changed), 100 times each: `index_impact.csv` (p50, p95) and `index_explain.txt` (MySQL's own `EXPLAIN ANALYZE`
for every case). Remember to `--clean` afterwards: the synthetic listings are ACTIVE and would show up in searches.
This is separate SQL query-level evidence. Its projections, pagination and historical dataset differ
from the HTTP benchmark, so do not combine them into a same-workload three-way cache comparison.

### Cache comparison after US-15 part 1 (2026-11-28)

A fresh read-only comparison used the same 185 active listings, five fixed query patterns, separate single-worker APIs, local MySQL, and dedicated Redis 7.4. Each load level ran for five seconds. Catalog fingerprints and every response matched, with zero errors across all four runs.

| Concurrent users | Uncached p95 | Cached p95 | Uncached requests/s | Cached requests/s | Cache hit ratio |
|---|---:|---:|---:|---:|---:|
| 1 | 15.32 ms | 3.16 ms | 99.31 | 506.91 | 100% |
| 5 | 22.01 ms | 6.31 ms | 292.07 | 1168.36 | 99.91% |

These short local measurements validate the runner and comparison; they are not production capacity estimates. CPU/RSS samples cover only the supplied API process. Raw CSV, logs and graphs remain outside Git at the owner's request. The Kafka invalidator's end-to-end cost and the common-workload no-index comparison are recorded below. The older index experiment is not combined into these figures.

## Same-workload no-index control and the invalidator's cost (US-16 follow-ups)

**No-index mode (R-9.5 control).** Start a third uncached property-service with `SEARCH_IGNORE_INDEXES=1` and `REDIS_URL=""`:
search then adds `IGNORE INDEX (idx_prop_search, idx_prop_rating, idx_prop_host)` (the table is not changed) and reports
`meta.strategy: "mysql_no_index"`. Pass it to the same runner with `--noindex-base URL --noindex-pid PID`. The runner
refuses a no-index endpoint that does not prove `BYPASS/mysql_no_index`, requires byte-equal results and the same catalog
fingerprint as the indexed baseline, and adds `noindex` and `cached` rows to `metadata.json` `comparison` (speedup > 1 =
faster than the indexed baseline). The switch is for benchmarks only; it is off unless set.
`tests/integration/test_search_noindex.py` proves the switch changes the plan (MySQL `EXPLAIN`) but never the answer.

**Invalidator end to end.** With the full stack (`make up && make topics && make services-up`):

```bash
PERF_HOST_TOKEN=<a dedicated test host's token> .venv/bin/python tests/performance/invalidator_latency.py \
  --base http://127.0.0.1:8002 --updates 30 --out "$HOME/code/agent_outputs/airbnb-performance/invalidator"
```

It creates one listing in a fresh city, then for each price update times the request and the delay until the
`property-cache-invalidator` worker's bump of `search:ns:{city}` is visible (outbox -> property-relay -> Kafka -> worker).
That delay is the longest a search could stay stale if property-service's own bump were lost. The fixture is deleted
afterwards. property-relay polls every 0.2 s when idle, so up to 200 ms of the delay is the poll interval by design.

### Results (2026-11-29, Linux test machine, one uvicorn worker per mode, native MySQL 8.0, Redis 7)

Same 21,128 public listings (20,000 seeded with `seed_properties.py`), same five patterns, 10 s per level, zero errors,
every response equal across modes (catalog fingerprint `ff2192bc134efe92`). Modes ran one after another on one machine.

| Users | Indexed p95 | No-index p95 | Cached p95 | Indexed req/s | No-index req/s | Cached req/s | Hit ratio |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 279.0 ms | 205.0 ms | 6.0 ms | 9.2 | 10.3 | 217.0 | 100% |
| 5 | 721.5 ms | 553.2 ms | 25.6 ms | 17.7 | 20.8 | 261.2 | 99.16% |
| 10 | 1787.6 ms | 1158.2 ms | 44.9 ms | 15.8 | 20.6 | 326.9 | 100% |

Overall the indexes did **not** pay off on this mix, and the reason is per pattern (MySQL `EXPLAIN ANALYZE`, 100 runs
each, `index_impact.py` on the same table):

| Pattern | With indexes p50 | Without p50 | What MySQL did |
|---|---:|---:|---|
| city + price + type | 1.5 ms | 11.0 ms | range scan on `idx_prop_search` over 408 rows: **7x faster** |
| city | 13.1 ms | 12.2 ms | index lookup returns 6,243 of 21,576 rows, then sorts: no gain |
| city + dates + guests | 16.7 ms | 13.2 ms | same as city |
| amenities + rating (no city) | 124.6 ms | 69.7 ms | uses `idx_prop_search` on `status = 'ACTIVE'` alone (21,128 rows): **slower** than a table scan |
| no filter (page 3) | 36.7 ms | 12.5 ms | same: estimated 10,633 rows, really 21,128: **3x slower** |

Recommendation by pattern: keep the indexes, because selective searches (a city plus another filter) are where they win
by an order of magnitude. Searches without a city only filter on `status`, which 98% of rows share; the optimizer
underestimates that and picks the index anyway. A histogram on `status` did not change the plan (tried and removed;
MySQL does not use histograms for indexed columns). The fix to measure next is ignoring the listing indexes for searches
without a city. The cache removes the question for repeated searches: 21-46x lower p95 at 1-10 users.

Invalidator through the real chain (2026-11-29, a MacBook with Docker Desktop: MySQL, Kafka and Redis containers;
`make services-up` plus the cache-invalidator worker): 30 price updates, update request p50 29 ms (p95 34 ms); the
worker's bump visible p50 191 ms, p95 196 ms, max 198 ms after the update returned. That is outbox -> property-relay ->
Kafka -> worker, and most of it is the relay's 0.2 s idle poll: if property-service's own bump were ever lost, a search
could serve the old entry for about 0.2 s instead of up to the 60 s TTL. An earlier run with an in-process stand-in for
Kafka gave p50 159 ms, so the broker itself adds little.

## Booking requests, semantic cache, stage chart and dashboards (2026-11-29 runs)

Booking requests through Kafka (needs `make up`, `make topics`, the booking service on :8003 and the booking worker; seed listings first):

```bash
.venv/bin/python tests/performance/seed_properties.py --count 20000
.venv/bin/python tests/performance/booking_load.py --users 1,5,25 --seconds 30 --out "$HOME/perf-results/booking"
.venv/bin/python tests/performance/booking_load.py --users 1 --seconds 30 --think-ms 1000 --out "$HOME/perf-results/booking-paced"
.venv/bin/python tests/performance/booking_load.py --clean     # removes the test guest's reservations
.venv/bin/python tests/performance/seed_properties.py --clean
```

It drives `jmeter/booking_request_load.jmx` (one unique Idempotency-Key and random dates per request, 202 expected), waits for the
worker to create every reservation, and reports accepted per second, latency, catch-up time and, per request, the time from the
saved API request to the reservation row (`e2e_*` columns). Without `--think-ms` users send as fast as they can, so above the
worker's capacity the end-to-end time is queueing; use `--think-ms` for a rate below capacity.

Semantic cache benchmark (needs Ollama with the parser model and `nomic-embed-text`, and MongoDB):

```bash
OLLAMA_MODEL=qwen3:8b .venv/bin/python tests/performance/semantic_cache_bench.py --out "$HOME/perf-results/semantic-cache" --mongo
```

Four configurations of the AI request intake (B, B+S, B+S+K, B+S+K+Other) at 100 users, then the four-bar chart. Needs the stack and
services up (`scripts/run_services.sh up`), Ollama with `qwen3:8b` and `nomic-embed-text`, 20,000 seeded listings, and Docker for the Kafka
offset resets. It restarts the parser, the property service, the recorder and the watchdog for each configuration and restores them after:

```bash
.venv/bin/python tests/performance/seed_properties.py --count 20000
.venv/bin/python tests/performance/ai_intake_compare.py --users 100 --seconds 300 --out "$HOME/perf-results/four-configs"
.venv/bin/python tests/performance/ai_intake_compare.py --clean     # removes the test guest's AI tasks and restores the services
.venv/bin/python tests/performance/four_bar_chart.py --summary "$HOME/perf-results/four-configs/ai_intake_summary.csv" --out four_bar.svg
```

Run it with the debate agents healthy (restart them after any heavy load) and expect about 30 minutes. Use `--only BS,BSK` to run some
configurations. The runner raises the parser's model timeout (`PARSER_TIMEOUT_S`) and harness deadline (`PARSER_DEADLINE_S`) and the task
timeout for every configuration; with the shipped defaults the model times out on a CPU and the semantic cache is never used.

JMeter HTML dashboards come from any results file: `jmeter -g results.jtl -o <empty folder>`. The ones for the 2026-11-29 runs are
in `docs/evidence/perf/jmeter-20261129/dashboards/` (search pass 2 at 100 users in each mode, and booking at 25 users; open a
folder's `index.html`; the four-configuration dashboards are under `docs/evidence/perf/four-configs-20261130/dashboards/`). The other levels are in each run's `summary.csv`. The raw `.jtl` files, JMeter logs and properties stay on
the machine that ran them.
