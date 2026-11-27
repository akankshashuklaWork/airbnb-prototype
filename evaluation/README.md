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

The runner reports both properties selected by only one reviewer and positions where the reviewers ranked different properties. The human ceiling is the average of each reviewer's precision@10, recall@10, and rank of the adjudicated top choice against the adjudicated relevant set. The adjudicated relevant set can contain one to ten properties. If the adjudicated top choice is absent from a ranking, its rank is the length of that ranking plus one and the miss is counted.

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

## Current completion boundary

The code and generated dataset are ready for team labeling. The benchmark results are intentionally not present until two people complete the independent labels, an adjudicator resolves them, and all four real system configurations produce timestamped rankings. Those human tasks and live system runs are not completed by generating this tooling.
