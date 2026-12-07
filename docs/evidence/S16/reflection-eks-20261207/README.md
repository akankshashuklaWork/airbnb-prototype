# Reflection and self-improvement checks on the AWS EKS deployment, 2026-12-07 (brief 7.5.3, US-40)

Run on the deployed system on AWS EKS, in the isolated namespace `airbnb-bench` (see
`../benchmark-eks-20261207/README.md`: same image as the demo, rules parser). Commands from `services/ai-service` in
the runner pod. The reflection on/off comparison over all 50 benchmark requests is in
`../benchmark-eks-20261207/reflection-comparison-50.json`.

## Live reflection case (repeat of `../reflection-live-case-20261206/`)

`setup_k8s.py` and `probe_k8s.py` are that folder's `setup.py` and `probe.py` with only the addresses changed to the
Kubernetes service names (`sed`; nothing else). `setup-output.json` is the city and the three listings (HOUSE $180,
CONDO $90, APARTMENT $95); `request.txt` the request sent.

| | Reflection on (`live-reflection-on.json`) | Reflection off (`live-reflection-off.json`) |
|---|---|---|
| How | `AI_REFLECTION=on` (default) | `AI_REFLECTION=off` in the namespace's `app-config`, AI processes restarted, then set back to `on` |
| Risk agent's ranking | HOUSE only; reflection cycles 1, action **REVISE** | HOUSE, CONDO, APARTMENT; cycles 0 |
| Final | CONSENSUS, the HOUSE, **no runner-up** | CONSENSUS, the HOUSE, runner-up the **CONDO** (wrong type) |
| Task | `task-42cf14bc-3aca-4fa3-b9e2-423eabd6ba71` | `task-30ea1f26-c13e-42c6-9845-6f0622c83d03` |

Same behaviour as on the laptop. One earlier "on" probe (`task-aae2f677-13f0-4247-8642-10eae6c34803`) also ran; its
output was overwritten when the probe was run again after a mistake in a follow-up command, so only the second is here.

## Self-improvement: promote and rollback without a restart (repeat of `../b1/`)

`python -m app.harness.version_check --agent matcher` and `--agent value` (`version-check-matcher.json`,
`version-check-value.json`). Both `passed: true`: before the promote the agent used its fixed version, the promote
switched the recorded version (`matcher-v2-check-…`, `value-v2-check-…`) and changed the scores, the rollback restored
`matcher-v1` / `value-v1` and the same ranking, every debate finished. For the matcher the promote kept the top choice;
for the value agent it changed it.

The candidate-evaluation path (run the 50 requests with `value-v2` before promoting it) is the `value-v2` run in
`../benchmark-eks-20261207/`.

## US-40 fixtures

`python -m evaluation.us40_extras --output us40-fixture-results.json` (from the repository root). These are
`synthetic-fixtures`, not measurements of the agents (see `evaluation/README.md`).

## Did not work: `reflection_check`

`python -m app.harness.reflection_check --label eks-reflection-on` exited 1 (`reflection-check-on.json`: no opinions,
no recommendation). Cause, checked in MongoDB: its three listings ($120 with wifi and kitchen, $90 with none, $95 with
wifi) and its request (under $100, wifi and kitchen) leave an empty candidate pool, because since #165 search keeps only
listings that meet the budget and every required amenity. With no candidates the debate ends NO_MATCH before any agent
gives an opinion. The script predates #165; it is not an EKS problem and was not changed here. The live case above is
the working reflection demonstration.
