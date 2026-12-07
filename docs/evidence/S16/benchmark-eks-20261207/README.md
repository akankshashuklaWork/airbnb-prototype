# The 50-request benchmark on the AWS EKS deployment, 2026-12-07

The same three runs as `../benchmark-independent-labels-20261206/` (laptop), repeated on the deployed system on AWS
(EKS, us-east-2, 2 x t3.xlarge nodes) to show the result does not depend on one laptop. Scored against the same
committed labels (`evaluation/labels/`, adjudication 2026-12-06T23:52:13Z); every run started after it.

**Result: identical to the laptop run.** All three `metrics.csv` files are byte-for-byte the same as the laptop's, and
all 600 rankings (3 runs x 4 configurations x 50 requests) are the same, property for property.

## Where it ran

- A namespace of its own, `airbnb-bench`, on the cluster that serves the demo. The demo namespace `airbnb` and its data
  were not touched. `setup/make_bench.py` renders it from the deployment files: the same backend image as the demo
  (`backend:1ec87e7`, service code identical to `main` at the time), the same 28 processes, its own Kafka, MySQL, MongoDB
  (database `rental_benchmark`) and Redis, its own generated secrets.
- No Ollama in that namespace, so the parser used its rules in every debate, as in every earlier benchmark run.
- `setup/runner.json` is the pod the harness ran from (the repository copied in with `git archive HEAD`). The account id
  in the image name is replaced by `<ACCOUNT>`.
- The deployment files `setup/make_bench.py` reads (`infrastructure/eks/`) are on the deployment branch, not yet on `main`.

## What was run (from `services/ai-service` in the runner pod)

1. `python -m app.harness.benchmark_seed` (MySQL port 3306): 200 properties and 200 `property_features`, dataset
   `us37-v1-274f1fca8c60f3d4`.
2. `python -m app.harness.benchmark_run --output runs/RUN --label LABEL --user-url http://user-service:8001 --ai-url http://ai-service:8007`, three times:

| Run | Setting | Started (UTC) | Finished, errors | Median / p95 latency |
|---|---|---|---|---|
| `runs/main` | reflection on, value-v1 | 2026-12-07 10:14:03 | 50, 0 | 764 / 1,405 ms |
| `runs/reflection-off` | `AI_REFLECTION=off` in the namespace's `app-config`, AI processes restarted | 2026-12-07 10:16:11 | 50, 0 | 687 / 1,361 ms |
| `runs/value-v2` | reflection on; `AI_EVALUATE_VERSION` pointing at `evaluation/versions/value-v2.json` (mounted into the value agent only) | 2026-12-07 10:18:13 | 50, 0 | see `run-log.json` |

3. `python -m evaluation.runner --labels-dir evaluation/labels --runs-dir runs/RUN --output-dir metrics/RUN`, then
   `python -m app.harness.reflection_compare --on runs/main --off runs/reflection-off` (`reflection-comparison-50.json`)
   and `python -m app.harness.version_compare --before runs/main --after runs/value-v2` (`value-v2-comparison-50.json`).

## Results (`metrics/main`, same numbers as the laptop)

| Configuration | Precision@10 | Recall@10 | Mean rank of the top choice | Top choice missed |
|---|---|---|---|---|
| Human "ceiling" | 0.449 | 0.754 | 52.18 | 25% |
| Filter-count baseline | 0.578 | 0.932 | 10.2 | 4% |
| Single-agent matching | 0.580 | 0.934 | 14.06 | 6% |
| Full debate without the auditor | 0.540 | 0.889 | 11.7 | 4% |
| Full debate with the auditor | 0.540 | 0.889 | 11.7 | 4% |

- Reflection on against off: no recommendation or ranking changed; both runs 50 CONSENSUS, matcher and risk KEEP in all
  50. Reflection cost about 77 ms at the median on these requests.
- value-v2 against value-v1: recommendations changed in R-008, R-015 and R-048, the debate's ranking in 20 requests,
  precision and recall unchanged, family mean rank 2.5 to 2.4, work-trip 3.0 to 3.1. No net improvement.
- Recommendations outside the relevant set: R-004, R-009, R-014, R-015, R-024, R-034, R-039, R-049 (the same 8).

What these numbers mean, and their limits, is written up in `../benchmark-independent-labels-20261206/README.md`; this
rerun changes none of it. The rerun shows the pipeline is deterministic with the rules parser and behaves the same on
Kubernetes (separate pods, Kafka between them) as on one laptop. It says nothing about the Ollama parser.
