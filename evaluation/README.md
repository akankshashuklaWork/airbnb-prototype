# US-37 evaluation benchmark

This directory contains a deterministic synthetic property pool, 50 natural-language requests in five categories, independent-label templates, and an evaluation runner. The generator creates 200 fixed properties and never generates reviewer labels or system rankings.

## Generate the fixed dataset and label templates

From the repository root, run:

```sh
python -m evaluation.generate_dataset
```

The command writes `evaluation/data/property_pool.json`, `evaluation/data/requests.json`, and templates under `evaluation/templates/`. The same generator version and seed produce the same dataset ID and contents.

## Labeling protocol

Before any system benchmark run:

1. Give `reviewer_a.template.json` and `reviewer_b.template.json` to two different people. They should work independently and should not view each other's rankings.
2. Each reviewer fills in a distinct `labeler_id`, an ISO-8601 UTC `labeled_at` timestamp, and exactly ten ordered property IDs for each request.
3. After both reviews are complete, complete `adjudication.template.json`. For each request, record one to ten relevant property IDs, the adjudicated top choice, a timestamp after both reviews, and a note explaining any disagreement.
4. Copy the completed files to `evaluation/labels/reviewer_a.json`, `reviewer_b.json`, and `adjudication.json`.

The runner reports both properties selected by only one reviewer and positions where the reviewers ranked different properties. The human ceiling is the average of each reviewer's precision@10, recall@10, and rank of the adjudicated top choice against the adjudicated relevant set. The adjudicated relevant set can contain one to ten properties. If the adjudicated top choice is absent from a ranking, its rank is the pool size plus one (201 for the 200-property pool). That is the same number for every configuration and for the human ceiling, so mean ranks can be compared whatever the length of each system's list; the miss is also counted separately in the miss rate.

Commit the three label files in a commit of their own before any file exists in `evaluation/raw-runs/`. The timestamps inside the files are typed by people; the git history is the independent evidence that labels came first (REQ-AI-22).

Do not run the systems until the independent labels and adjudication are complete. Each raw system run must record a `run_started_at` later than the adjudication timestamp.

## System run input format

Place one JSON file per configuration in `evaluation/raw-runs/`:

```json
{
  "dataset_id": "the dataset_id from both generated data files",
  "config": "filter_count_baseline",
  "run_started_at": "2026-11-26T20:00:00Z",
  "rankings": {
    "R-001": ["P-0001", "P-0002", "P-0003", "P-0004", "P-0005", "P-0006", "P-0007", "P-0008", "P-0009", "P-0010"]
  }
}
```

Each configuration must include all 50 request IDs. Each ranking must contain at least ten unique property IDs from the fixed pool, in ranked order. The supported configurations are `filter_count_baseline`, `single_agent_matching`, `full_debate_without_auditor`, and `full_debate_with_auditor`. The human ceiling is calculated from the independent labels.

## Run and outputs

After labels and all four system outputs exist, run:

```sh
python -m evaluation.runner
```

The runner validates dataset identity, counts, labels, adjudication, ranking contents, and timestamps before writing `evaluation/results/metrics.json` and `metrics.csv`. The CSV contains overall and per-category rows for all four system configurations and the human ceiling. MongoDB persistence is optional:

```sh
MONGO_URL=mongodb://127.0.0.1:27017 MONGO_DB=rental_mongo python -m evaluation.runner --persist-mongo
```

The script does not create labels, simulate system outputs, or claim benchmark results when required inputs are missing.

## Open decision: how the four configurations rank THIS pool

The runner accepts only the ids in `property_pool.json` (`P-0001` to `P-0200`). The real system searches property-service, which returns its own property ids, and the runner would reject them as unknown. Something has to connect the two before the two full-debate runs can be produced. Two options; neither is built yet:

1. **Seed the pool into property-service's MySQL** with these ids, so the real search, parser and agents see exactly this pool. This has to be a script that writes the tables directly: the create API cannot set `rating` or `review_count` (they come from reviews), and the "best-rated" requests depend on them.
2. **Run the agents offline over an in-memory pool** loaded from `property_pool.json`, with no database. Simpler, but the run no longer goes through property-service.

Decide before the full-debate runs. The labels stay valid either way, because they are written against these ids.

## Not part of this change

- The wider seed of REQ-DB-04 (hosts, guests, reservations and reviews, deterministic, with tension cases). This change is the property pool and the 50 requests only.
- The labels, the adjudication and the four system runs (people and the agents that do not exist on `main` yet: matching, value, risk and fairness).
- The 50 requests come from five templates (ten each) and none has dates. That meets the requirement but shows little of what the debate adds; a few harder requests with competing constraints would help. Changing them changes the dataset id, so do it before the label sheets are handed out.

## Current completion boundary

The code and generated dataset are ready for team labeling. The benchmark results are intentionally not present until two people complete the independent labels, an adjudicator resolves them, and all four real system configurations produce timestamped rankings. Those human tasks and live system runs are not completed by generating this tooling.

## US-40 fixture evaluation

Run the isolated extras fixtures from the repository root:

```sh
python -m evaluation.us40_extras --output /tmp/us40-fixture-results.json
```

The report covers the five one-cycle reflection checks, reflection-on and reflection-off accuracy, latency, and approval rate, five adversarial fairness cases, a rejected-alternative comparison with a weight perturbation, and example candidate-version metrics against a previous version and a baseline. The output labels these values as `synthetic-fixtures`. They are not measurements of the recommendation agents.

The fairness evaluator removes an unrequested factor for its counterfactual ranking. A changed ranking is marked `UNFAIR` and includes the revised ranking. Requested factors are retained. Missing evidence is `INCONCLUSIVE`. The comparison report stores scores and rankings separately from explanation text.

The AI service stores owner-submitted feedback with its task trace, recommendation, decision, and reason. Reviewer version routes require `AI_REVIEWER_TOKEN` in the `X-Reviewer-Token` header. Configure that secret outside the repository. A candidate record in `agent_versions` must have `status: CANDIDATE` and an `evaluation` object containing `candidate`, `previous`, and `baseline` metrics. Promotion is a reviewer action. Rollback targets the currently active version and restores the version named by its `previous_version_id`.

The matcher and value agents read their ACTIVE record from `agent_versions` for every new request, so a promote or rollback takes effect on the next debate without a restart. A usable record has a `weights` object with exactly the agent's factor names (matcher: `price_fit`, `amenity_fit`, `rating_fit`; value: `rating_price_ratio`, `amenity_extras`, `review_confidence`), each a number from 0 to 1, adding up to 1. When there is no ACTIVE record, or the record is not usable, the agent uses its fixed weights and records `matcher-v1` or `value-v1`, and a record that is not usable is logged as a warning. Each round 0 opinion stores the version it used in `agent_version`. On startup each agent inserts its fixed weights as `matcher-v1` or `value-v1` with status ACTIVE when the agent has no ACTIVE version and that record does not exist yet, so the first promote has a previous version to roll back to. `python -m app.harness.version_check` (run from `services/ai-service` with the stack up and `AI_REVIEWER_TOKEN` set) with `--agent matcher` or `--agent value` runs one request before a promote, after it, and after the rollback, and checks the recorded version and the agent ranking each time. For the value agent it sets test ratings on its own two listings, because new listings have no ratings.

The fixtures do not replace the pending human labels, adjudication, real agent runs, or the real reflection hook. The current base branch does not contain the matcher, value, and risk agents needed to measure their performance or apply fairness revisions to production ranking behavior. Candidate creation from a completed real benchmark is also not wired to an API endpoint.

## Live reflection

The matcher and risk agents run five checks on their own round 0 ranking before they publish it, with one initial pass and at most one revision:

| Check | Matcher | Risk |
|---|---|---|
| constraint | every ranked property meets the city, guest count, property type and minimum rating | the same |
| evidence | every score is the sum of its weighted factors, each factor within its weight | every score comes from the assessed signals, each signal has evidence, confidence matches the signal coverage |
| risk | no property over the budget ranks above every property within it | flags match the signal results, and no flagged property ranks above one with no flags |
| conflict | each property is ranked once, scores are 0 to 1 and in order | the same |
| action | the ranking only names this task's pool and is not empty | the same |

When every check passes the action is `KEEP`. When only the constraint, evidence or risk check fails and names properties, the agent drops those properties once and runs all five checks again: `REVISE` if they all pass, otherwise `REJECT`. A failed conflict or action check, or a revision that would leave no property, is `REJECT`. A rejected opinion is still published with its original ranking, so the trace shows what was rejected and why. The result is stored in the opinion as `reflection` with `cycles`, the first pass `checks`, `action`, `reason`, and `revision` when one ran.

`AI_REFLECTION=off` turns this off for the on and off comparison: the agents then publish exactly what they published before (one check, `cycles` 0). `python -m app.harness.reflection_check --label NAME` (from `services/ai-service`, stack up) runs one request with a budget against three new listings and saves both agents' reflection and the final recommendation. The comparison of precision, latency and approval on the 50 requests needs the human labels and is not run yet.
