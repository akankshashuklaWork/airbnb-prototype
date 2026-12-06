# US-37 evaluation benchmark

This directory contains a deterministic synthetic property pool, 50 natural-language requests in five categories, independent-label templates, and an evaluation runner. The generator creates 200 fixed properties and never generates reviewer labels or system rankings.

## Generate the fixed dataset and label templates

From the repository root, run:

```sh
python -m evaluation.generate_dataset
```

The command writes `evaluation/data/property_pool.json`, `evaluation/data/requests.json`, and templates under `evaluation/templates/`. The same generator version and seed produce the same dataset ID and contents.

## Labeling protocol

To get a second real human pass, see [LABELING.md](LABELING.md) (a one-file tool that exports `reviewer_c.json`).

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

Each configuration must include all 50 request IDs. Each ranking must contain 1 to 200 unique property IDs from the fixed pool, in ranked order. A system may return fewer than ten: the AI pool holds only properties that meet the guest's budget, required amenities and minimum rating (#165), and some requests have fewer than ten such properties. The empty places count as misses, so precision@10 is still the number of relevant properties in the first ten divided by ten, and a top choice that is not returned gets the miss rank below. The supported configurations are `filter_count_baseline`, `single_agent_matching`, `full_debate_without_auditor`, and `full_debate_with_auditor`. The human ceiling is calculated from the independent labels.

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

## How the four configurations rank this pool

The pool is seeded into a MySQL of its own, and the 50 requests go through the full live system: user-service, the AI API, Kafka, the parser, property-service search, the matcher, value, risk and auditor agents and the chair. The dev MySQL is not used, because it holds other listings in the same five cities and search would mix them into the pools.

1. Start the benchmark MySQL (port 3317, its own volume, the same schema files as the dev MySQL):

   ```sh
   docker compose -p rental-benchmark -f evaluation/docker-compose.benchmark.yml up -d
   ```

2. Seed it, from `services/ai-service`:

   ```sh
   python -m app.harness.benchmark_seed
   ```

   It writes the 200 properties with their `P-` ids, prices, capacities, ratings, review counts and amenities straight into `property_db` (the create API cannot set ratings), and a synthetic `property_features` document per property in MongoDB for the risk agent, derived from the property id as in `app.agents.seed_features`. It refuses a database that holds any other property, so it cannot write into the dev MySQL, and it never overwrites feature data that is not synthetic. Running it again changes nothing.

3. Start the stack against it, with the search cache in a Redis database of its own:

   ```sh
   MYSQL_PORT=3317 REDIS_URL=redis://127.0.0.1:6380/5 scripts/run_services.sh up
   ```

4. Run the 50 requests, from `services/ai-service`:

   ```sh
   python -m app.harness.benchmark_run --output ../../evaluation/raw-runs --label reflection-on
   ```

   It refuses `evaluation/raw-runs` until `evaluation/labels/adjudication.json` exists. For trial runs give another folder. It writes one file per configuration in the format above and `run-log.json` with, per request, the text sent, `task_id`, `trace_id`, parser, pool size, latency, final outcome, each agent's version and reflection result, whether the replay of the stored decision matched, and whether the auditor changed the recommendation. It exits with 1 when any request failed.

What each configuration is, for one request:

| Configuration | Ranking |
|---|---|
| `filter_count_baseline` | the task's search pool, ordered by the number of filters each property meets (price within budget, each required amenity, minimum rating when asked), ties kept in search order (rating, highest first). No model. Since #165 the pool holds only properties that meet the budget, required amenities and minimum rating, so every property ties and this is the search order. |
| `single_agent_matching` | the matcher's round 0 ranking (its top 10) |
| `full_debate_with_auditor` | the chair's recommendation, its runner-up, then the chair's consolidated ranking of the three round 0 opinions |
| `full_debate_without_auditor` | the same debate replayed through the chair's decision code with the auditor's challenge, response and vote removed (`app.harness.case_check.without_auditor`), then the same consolidated ranking |

The configurations without the auditor and with it come from the same debate: the other agents never see the auditor's messages, so removing them changes only the chair's decision, and the comparison isolates the auditor.

What the run adds to or cannot carry from the pool:

- The prompts have no dates. Without dates the chair cannot re-check availability (until 2026-12-05 that also ended every such debate in `NO_MATCH`; it now recommends a place and records that availability was not checked). Every prompt is sent with the same stay appended, "The stay is from 2027-03-10 to 2027-03-13." The benchmark MySQL has no bookings, so every property is free on those nights and the labels stay valid. `run-log.json` records the exact text sent.
- `neighborhood` and `outdoor_access` have no column in `property_db`. They are written into the title and description, which no agent reads, so the system cannot use them; the labels may.
- `bedrooms` and `bathrooms` are not in the pool and are stored as 1; no agent reads them. `cleaning_fee` is 0.
- `pet_friendly` is added to the amenity table of the benchmark MySQL only. The dev schema leaves it out on purpose for the R-13.12 change request.
- Host and review risk signals do not exist for the pool, so the risk agent reads synthetic values; they are the same in every run.
- Since #165 search returns only the properties that meet the guest's budget, required amenities and minimum rating, so all four configurations rank the same set and differ only in order, and 33 of the 50 requests have fewer than ten such properties in the pool (between 1 and 27 per request). The labels were made against the whole pool, so a labeled property over budget cannot be returned and counts as a miss.
- When Ollama is not running the parser uses its rules. On these 50 prompts with the stay appended, the rules read the city, guests, budget, required amenities and dates exactly as the dataset's `constraints` in all 50.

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

To measure a candidate before it is promoted, start the stack with `AI_EVALUATE_VERSION=PATH` pointing at a version file such as `evaluation/versions/value-v2.json` (`agent`, `version_id`, `weights`). The agent it names uses those weights instead of its ACTIVE version and records that `version_id` in every opinion; the file is checked like a registry record and a bad file stops the agent. Run `app.harness.benchmark_run` once without the setting and once with it, then `python -m app.harness.version_compare --before FOLDER --after FOLDER`. B4's run is in `docs/evidence/S16/b4/`.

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

`AI_REFLECTION=off` turns this off for the on and off comparison: the agents then publish exactly what they published before (one check, `cycles` 0). `python -m app.harness.reflection_check --label NAME` (from `services/ai-service`, stack up) runs one request with a budget against three new listings and saves both agents' reflection and the final recommendation. For the comparison on the 50 requests, run `app.harness.benchmark_run` once with the stack started with `AI_REFLECTION=on` and once with `AI_REFLECTION=off`, each into its own folder, then:

```sh
python -m app.harness.reflection_compare --on ON_FOLDER --off OFF_FOLDER --output comparison.json
```

It reads the reflection mode from the stored opinions (cycles 1 or 0) and refuses two runs that are not one on and one off. It reports, for each run, errors, latency (median, 95th percentile, mean, maximum), each agent's reflection actions, outcomes and an approval check, and lists the requests whose recommendation or ranking changed. The approval check is not a person's approval: it counts the recommendations that meet the city, guest count, budget and every required amenity of the request, the checks the D9 approval study used. Precision, recall and rank for each run come from `python -m evaluation.runner --runs-dir FOLDER --output-dir RESULTS` once the adjudicated labels exist.
