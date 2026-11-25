# Performance tests (US-38)

Scripts that measure the running system. Results and graphs go to `docs/evidence/perf/`; the write-up is
`docs/performance-report.md`. They are not part of `make test` or CI: they take minutes and need the Docker stack.

## Search under load (REQ-PERF-01)

```
make up                                                           # MySQL (and the rest of the stack)
.venv/bin/python tests/performance/seed_properties.py --count 2000 # synthetic listings, host `host-perf`
PYTHONPATH=shared/event-contracts/src:shared/platform/src:shared/api-contract/src \
  .venv/bin/uvicorn app.main:create_property_app --factory --port 8002 --app-dir services/property-service
.venv/bin/python tests/performance/search_load.py --out docs/evidence/perf/search
.venv/bin/python tests/performance/seed_properties.py --clean      # remove the synthetic listings
```

`search_load.py` runs 1, 5, 10, 25, 50 and 100 virtual users for 15 s each (`--users`, `--seconds`), then times each of the
five searches alone. Output: `search_load.csv`, `search_workloads.csv`, `search_load.json` (machine, data size, workload),
`throughput.svg`, `latency.svg`. The graphs are plain SVG written by `svgchart.py`, so nothing needs installing.

Limits to keep in mind when reading the numbers: the load generator and the service share one machine; the service is one
uvicorn worker; MySQL runs in Docker on the same machine; there is no cache yet (US-15).

## What the search indexes are worth (REQ-PERF-05)

```
.venv/bin/python tests/performance/seed_properties.py --count 20000   # a bigger table shows more
.venv/bin/python tests/performance/index_impact.py --out docs/evidence/perf/index
```

Runs the same five search queries straight on MySQL with the indexes and with `IGNORE INDEX` on the three search indexes (the
table is not changed), 100 times each: `index_impact.csv` (p50, p95) and `index_explain.txt` (MySQL's own `EXPLAIN ANALYZE`
for every case). Remember to `--clean` afterwards: the synthetic listings are ACTIVE and would show up in searches.
