# Four-configuration AI intake run on EKS, parser before and after (2026-12-07)

JMeter 5.6.3, 100 users, 300 s per configuration, 10 s ramp-up, against `POST /ai/requests` (each user polls until
the parser stage ends). Namespace `airbnb-bench` on the EKS cluster: its own Kafka, MySQL, MongoDB
(`rental_benchmark`) and Redis, 20,000 perf listings. Ollama (`qwen3:8b`, `nomic-embed-text`) runs alone on a
temporary 16-vCPU node (c7i.4xlarge). Every configuration ran on the same node.

- **before** = image `backend:1ec87e7` (main at the time)
- **after** = image `backend:parser-49fedeb` (this branch: the model is asked not to think, and with
  `SEMANTIC_MISS=rules` a cache miss is answered by the rules parser at once while the model fills the cache in the
  background)

How to repeat it: `infrastructure/eks/bench/run.sh full` (on the deploy branch; `README.md` there).

## Results (successes per second in the 300 s window)

| Config | What it adds | before | after |
|---|---|---|---|
| B | 1 parser, no cache | 0.007 (1 success) | 0 (0 in the window) |
| B+S | semantic cache | 0.013 (2) | **7.82** (2,333 OK, 2 failed; p50 12.7 s, p95 17.0 s) |
| B+S+K | 3 parser consumers | 0 | **4.73** (1,414 OK, 292 failed; p50 17.0 s, p95 19.8 s) |
| B+S+K+Other | 3 recorder consumers | 0 | **7.87** (2,351 OK, 6 failed; p50 10.8 s, p95 24.8 s) |

**Latest B+S run (new code) with the MongoDB indexes applied** (18:59Z, 100 users, 120 s): 903 of 903 OK, **7.58 per
second**, p50 11.3 s, p95 24.8 s, 0 failures. Dashboard: `index-check/demo-1859Z-with-indexes/dashboard/index.html`.
See the caveat below.

Source: `ai_intake_summary.csv`. Dashboards: `dashboards/<config>/index.html` (none for configurations with 0 round
trips: there was nothing to chart).

## What the numbers mean

- **before:** with model thinking on, one parse took about 88 s on this node (885 tokens); thinking off, about 10 s
  (91 tokens). Every request waited for the model, so tasks queued behind each other (head-of-line blocking) and
  almost none finished inside the window. The zeros are tasks still WAITING when the window closed; they timed out
  later (watchdog 900 s).
- **after, B:** no cache, so every request still waits for the model: 0 in the window (8 finished after it).
- **after, B+S / B+S+K+Other:** cache hits answer at once, misses get the rules answer at once; the remaining limit is
  the debate agents (one replica each), about 8 requests per second.
- **after, B+S+K:** the 292 failures are tasks the debate marked FAILED ("round-zero opinion quorum was not met before
  its deadline") before the poll saw the parse finish. This is the debate stage, not the parser.
- **Three recorders** made no measurable difference (B+S+K+Other ≈ B+S): recording is not the bottleneck.
- Warm-up: the old code parsed 6 of the 8 distinct requests into the cache before the run, the new code 8 of 8
  (`warm-cache-before.json`, `warm-cache-after.json`; `metadata.json`).

One run per configuration: no repeats, so no variance figure.

## Files

`ai_intake_summary.csv`, `metadata.json`, `request_texts.txt` (the 24 texts in rotation), `warm-cache-*.json`,
`*-roundtrips.jtl` (one line per finished round trip), `*-jmeter.log`, `raw/*.jtl.gz` (every HTTP sample, gzipped),
`dashboards/`, `driver.log`.

## Caveat found afterwards: MongoDB indexes

`databases/mongodb/001_init.js` creates its indexes in `rental_mongo` only, so this run's database `rental_benchmark`
had no `task_id`/`trace_id` indexes on `ai_tasks`: every agent lookup scanned the collection, and it grew with every
configuration (later configurations ran against more tasks). The numbers above were measured that way. Two 120 s B+S
(new code) runs, same settings, at about 7,900 tasks in the collection. Each folder in `index-check/` has the summary,
metadata, JMeter log, round trips, raw samples (gzipped) and the HTML dashboard:

| When | Indexes | Successes | Failures | per second | p50 | p95 |
|---|---|---|---|---|---|---|
| 18:47Z (`demo-1847Z-no-indexes/`) | missing | 185 | 188 | 1.56 | 32.7 s | 41.0 s |
| 18:59Z (`demo-1859Z-with-indexes/`) | applied (`run.sh indexes`) | 903 | 0 | 7.58 | 11.3 s | 24.8 s |

All 188 failures were "round-zero opinion quorum was not met before its deadline".
