# JMeter AI intake benchmark on EKS (namespace `airbnb-bench`)

Repeats the 2026-12-07 four-configuration run (B, B+S, B+S+K, B+S+K+Other) with the same settings, for example live
during the demo. It never touches the demo namespace `airbnb` (the driver refuses it).

## Commands

| Command | What it does | Time |
|---|---|---|
| `infrastructure/eks/bench/run.sh check` | Checks the node, Ollama placement, models, ECR images, 20,000 listings, MongoDB indexes, deployments | ~20 s |
| `infrastructure/eks/bench/run.sh demo` | New parser code, B+S only (`BSn`), 100 users, 120 s | ~7 min (cache warm-up included) |
| `infrastructure/eks/bench/run.sh after` | New parser code, all four (`Bn,BSn,BSKn,BSKOn`), 300 s each | ~30 min |
| `infrastructure/eks/bench/run.sh full` | Old and new code, all eight, exactly as on 2026-12-07 | ~80 min |
| `infrastructure/eks/bench/run.sh indexes` | Applies the demo database's MongoDB init (49 indexes) to `rental_benchmark`; adds only, safe to repeat | ~5 s |
| `infrastructure/eks/bench/run.sh setup` | Recreates the node group and namespace if they were removed, seeds 20,000 listings | ~25 min |

Results: `~/perf-results/<mode>-<UTC time>/` with `ai_intake_summary.csv`, `metadata.json`, the `.jtl` files and an
HTML dashboard per configuration (`<config>/index.html`, needs a local `jmeter` for the dashboards).

For the demo: run `check` first, then `demo`, then open `ai_intake_summary.csv` and `BSn/index.html`.

## Settings (kept as on 2026-12-07)

| Setting | Value |
|---|---|
| Cluster / context | `airbnb-prototype`, us-east-2, AWS profile `airbnb-prototype` |
| Code before | `airbnb-prototype/backend:1ec87e7` (every process) |
| Code after | `airbnb-prototype/backend:parser-49fedeb` (AI processes; branch `feature/ai-parser-background-fill`: thinking off, rules answer on a cache miss) |
| Ollama | `qwen3:8b` + `nomic-embed-text`, on node group `bench-ollama` (c7i.4xlarge, 16 vCPU, label/taint `bench-ollama`), 14 CPU / 12 GiB requested, 24 GiB limit |
| Load | 100 users, 300 s (demo: 120 s), JMeter 5.6.3 (SHA-512 checked), JDK image `eclipse-temurin:21-jre` pinned by digest |
| AI timeouts per run | `PARSER_TIMEOUT_S=150`, `PARSER_DEADLINE_S=200`, ai-watchdog `TASK_TIMEOUT_S=900` (restored afterwards) |
| Data | Own Kafka, MySQL, MongoDB (`rental_benchmark`), Redis; 20,000 `host-perf` listings |
| AI flags | `AI_REFLECTION=on`, `AI_FAULT_INJECTION=1` (as in the demo) |
| Semantic cache | Warmed per code version, snapshot restored before each cached configuration |

Files: `nodegroup.yaml` (temporary node), `make_bench.py` (namespace manifests), `run.sh` (this), and the driver
`tests/performance/ai_intake_compare_k8s.py`.

## Things to know

- **Cost:** the `bench-ollama` node is about $0.70/hour while it has 1 node. Scale it to 0 between runs
  (`eksctl scale nodegroup --cluster airbnb-prototype --name bench-ollama --nodes 0`) and back to 1 before a run;
  Ollama comes back on it and the models stay on the PVC. Deleting it is a separate decision.
- **Where it runs:** on AWS. JMeter runs in the pod `jmeter-load` inside the EKS cluster and calls the services of
  `airbnb-bench` directly; the laptop only starts it (kubectl) and draws the HTML dashboards afterwards.
- **MongoDB indexes:** `databases/mongodb/001_init.js` names `rental_mongo`, so `rental_benchmark` got none of its
  indexes and `ai_tasks` was scanned in full on every lookup; each run made the next one slower (2026-12-07 18:47Z
  demo test: 1.56 OK/s, 188 failed, at 7,862 tasks). Since 18:55Z the indexes are applied (`run.sh indexes`); the next
  demo test gave 903 of 903 OK, 7.58 per second. The 2026-12-07 four-configuration numbers were measured before this.
- **Recreating the namespace** with `setup` renders today's process list, which now includes `booking-worker-2` and
  `booking-worker-3` (PR #231). Those did not exist in the namespace on 2026-12-07; they do not take part in the AI
  intake path.
- **Expected outcome** (2026-12-07, successes per second): B+S 0.013 → 7.82, B+S+K 0 → 4.73, B+S+K+Other 0 → 7.87.
  A single run can differ; the full numbers and why are in `docs/evidence/perf/four-configs-eks-20261207/`.
- The S16 50-request benchmark is a different test: it needs Ollama unreachable (rules parser) and is not run here.
