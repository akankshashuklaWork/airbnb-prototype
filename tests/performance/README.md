# Performance tests

Scripts measure the running system. Historical results remain in `docs/evidence/perf/` and
`docs/performance-report.md`. Write full run output (per-request CSVs are large) outside the repository, for example
`~/code/agent_outputs/airbnb-performance/`, and commit the small summary (`summary.csv`, `metadata.json`, the graphs) under
`docs/evidence/<slice>/` so results can be checked later. Load tests are not part of `make test` or CI.

## Comparable search measurements (REQ-CACHE-04/05, REQ-PERF-01)

`cache_compare.py` runs the five existing HTTP search patterns through Locust. Every user cycles through
city; city/price/type; city/dates/guests; amenities/rating; and page 3 without a delay between requests.
The check-in date is mandatory and fixed across modes. Completed request counts per pattern are saved
because a time-bounded run can end partway through a cycle. Warm-up requests are outside the load sample.

Install `requirements-dev.txt`, identify the service PID, then run a bounded read-only baseline:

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

These short local measurements validate the runner and comparison; they are not production capacity estimates. CPU/RSS samples cover only the supplied API process. Raw CSV, logs and graphs remain outside Git at the owner's request. The Kafka invalidator's end-to-end cost and a common-workload no-index comparison remain follow-ups; the older index experiment is not combined into these figures.
