# Performance evidence: index

Everything we measured for performance lives in this folder, so the whole team works from the same numbers.
The written analysis is [`docs/performance-report.md`](../../performance-report.md); the plans and scripts are in
[`tests/performance/`](../../../tests/performance/).

**Load tool: Apache JMeter 5.6.3** (JDK 21), adopted 2026-11-29. The plans are `tests/performance/jmeter/*.jmx`
(search, booking request, AI intake). Before that date, the first US-16 search run used a Locust runner
(`docs/evidence/S4/us16/`, its CSV has a `locust_exit_code` column), and the US-38 folders below came from our own
Python scripts. Those results are kept as history; the numbers presented in the demo come from the JMeter runs.

| Folder | What it measures | Produced by |
|---|---|---|
| `four-configs-20261130/` | AI request intake at 100 users: B, B+S, B+S+K, B+S+K+Other (slide 5) + JMeter HTML dashboards | JMeter (`ai_intake_load.jmx`) via `ai_intake_compare.py` |
| `diagnosis-20261130/` | Why B+S+K+Other is slower: agents on vs off, monitor samples, parser/recorder service logs | JMeter + `diag_monitor.py` |
| `jmeter-20261129/search-pass1`, `search-pass2` | Property search: Redis cache vs no cache vs no index, 1-100 users | JMeter (`search_load.jmx`) via `cache_compare.py` |
| `jmeter-20261129/booking/` | Booking request load, paced and end-to-end | JMeter (`booking_request_load.jmx`) via `booking_load.py` |
| `jmeter-20261129/dashboards/` | JMeter HTML dashboards for the search and booking runs (open `index.html`) | `jmeter -g` |
| `semantic-cache-20261129/` | Semantic cache hit/miss timings | `semantic_cache_bench.py` |
| `us16-noindex-invalidator-*.txt` | US-16 follow-up: no-index control and Kafka cache-invalidator latency (summary only) | run on a Linux test machine, see file header |
| `four-bar-20261130.svg` | Four-configuration throughput chart (vector) | `four_bar_chart.py` |
| `charts/` | PNG charts and JMeter statistics screenshots used in the slides | screenshots of the dashboards above |
| `search/`, `index/`, `kafka/`, `ai/` | US-38 (2026-11-24): search load, index impact, Kafka consumer scaling, AI stream latency | `search_load.py`, `index_impact.py`, `consumer_scaling.py`, `ai_stream_latency.py` |
| `eks-search-booking-20261207/` | Search (Redis cache, 100 users) and booking requests (25 users) on the EKS deployment: JMeter in a pod in the cluster, HTML dashboards, worker outcome | JMeter (`search_load.jmx`, `booking_request_load.jmx`) in pod `jmeter-load` |
| `ai-debate-real-20261205/` | 10 real debates: time to first opinion, challenge, verdict, explanation; WebSocket delivery of 180 live messages (PERF-03, R-9.3) | `ai_debate_real_timing.py` |

## charts/

| File | Shows | Source data |
|---|---|---|
| `four-bar-20261130.png` | AI intake throughput: 0.06 / 0.31 / 0.34 / 0.20 completed per second | `four-configs-20261130/ai_intake_summary.csv` |
| `jmeter-statistics-B_Baseline.png` | JMeter statistics table, baseline (17 samples) | `four-configs-20261130/dashboards/B_Baseline_100users/` |
| `jmeter-statistics-BS_SemanticCache.png` | JMeter statistics table, semantic cache (90 samples) | `four-configs-20261130/dashboards/BS_SemanticCache_100users/` |
| `jmeter-throughput-B-vs-BS.png` | The two tables side by side | same as above |
| `search-throughput-100users.png` | Search at 100 users: no cache 22.9, no index 28.0, Redis 277.5 requests/s | `jmeter-20261129/search-pass2/summary.csv`, report table |
| `load-test-diagram.png` | Where the AI load test sits in the architecture | `docs/performance-report.md` |

Runs were on a single machine (single Kafka broker, Ollama on CPU); the machine and exact settings are in each folder's `metadata.json` or file header.
