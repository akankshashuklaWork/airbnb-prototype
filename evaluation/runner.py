from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from evaluation.generate_dataset import dataset_id_for

SYSTEM_CONFIGS = (
    "filter_count_baseline",
    "single_agent_matching",
    "full_debate_without_auditor",
    "full_debate_with_auditor",
)
TOP_K = 10


class EvaluationError(ValueError):
    pass


def _read_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise EvaluationError(f"Cannot read valid JSON from {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise EvaluationError(f"Expected a JSON object in {path}")
    return value


def _timestamp(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise EvaluationError(f"{field} must be a non-empty ISO-8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise EvaluationError(f"{field} must be a valid ISO-8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise EvaluationError(f"{field} must include a timezone")
    return parsed.astimezone(UTC)


def _validate_dataset(property_pool: dict[str, Any], request_set: dict[str, Any]) -> tuple[str, list[dict], list[dict]]:
    dataset_id = property_pool.get("dataset_id")
    if not isinstance(dataset_id, str) or not dataset_id or dataset_id != request_set.get("dataset_id"):
        raise EvaluationError("Property pool and request set must have the same non-empty dataset_id")
    if property_pool.get("schema_version") != 1 or request_set.get("schema_version") != 1:
        raise EvaluationError("Property pool and request set must use schema_version 1")
    if not property_pool.get("dataset_version") or property_pool.get("dataset_version") != request_set.get(
        "dataset_version"
    ):
        raise EvaluationError("Property pool and request set must have the same dataset_version")
    properties = property_pool.get("properties")
    requests = request_set.get("requests")
    if not isinstance(properties, list) or len(properties) < 200:
        raise EvaluationError("The fixed property pool must contain at least 200 properties")
    if not isinstance(requests, list) or len(requests) != 50:
        raise EvaluationError("The benchmark must contain exactly 50 requests")
    property_ids = [item.get("property_id") for item in properties if isinstance(item, dict)]
    request_ids = [item.get("request_id") for item in requests if isinstance(item, dict)]
    if len(property_ids) != len(properties) or any(not isinstance(item, str) or not item for item in property_ids):
        raise EvaluationError("Every property must have a non-empty string property_id")
    if len(set(property_ids)) != len(properties):
        raise EvaluationError("The property pool must have unique, non-empty property_id values")
    if len(request_ids) != len(requests) or any(not isinstance(item, str) or not item for item in request_ids):
        raise EvaluationError("Every request must have a non-empty string request_id")
    if len(set(request_ids)) != len(requests):
        raise EvaluationError("The request set must have unique, non-empty request_id values")
    categories = [item.get("category") for item in requests]
    if any(not isinstance(category, str) or not category for category in categories) or len(set(categories)) < 4:
        raise EvaluationError("The benchmark must cover at least four request categories")
    if any(not isinstance(item.get("prompt"), str) or not item["prompt"].strip() for item in requests):
        raise EvaluationError("Every benchmark request must include a non-empty natural-language prompt")
    if dataset_id != dataset_id_for(properties, requests):
        raise EvaluationError("The property pool or requests do not match their recorded dataset_id")
    return dataset_id, properties, requests


def _validate_reviewer(
    labeler: dict[str, Any], field: str, dataset_id: str, request_ids: set[str], property_ids: set[str]
) -> tuple[str, datetime, dict[str, list[str]]]:
    if labeler.get("dataset_id") != dataset_id:
        raise EvaluationError(f"{field} dataset_id does not match the benchmark dataset")
    labeler_id = labeler.get("labeler_id")
    if not isinstance(labeler_id, str) or not labeler_id.strip():
        raise EvaluationError(f"{field} must identify the human labeler")
    labeled_at = _timestamp(labeler.get("labeled_at"), f"{field}.labeled_at")
    rankings = labeler.get("rankings")
    if not isinstance(rankings, dict) or set(rankings) != request_ids:
        raise EvaluationError(f"{field} must provide a ranking for every benchmark request and no others")
    normalized = {}
    for request_id, ranking in rankings.items():
        if not isinstance(ranking, list) or len(ranking) != TOP_K:
            raise EvaluationError(f"{field} must rank exactly {TOP_K} properties for {request_id}")
        if any(not isinstance(property_id, str) for property_id in ranking):
            raise EvaluationError(f"{field} has invalid property IDs for {request_id}")
        if len(set(ranking)) != TOP_K or not set(ranking) <= property_ids:
            raise EvaluationError(f"{field} has duplicate or unknown property IDs for {request_id}")
        normalized[request_id] = ranking
    return labeler_id.strip(), labeled_at, normalized


def _validate_adjudication(
    adjudication: dict[str, Any],
    dataset_id: str,
    request_ids: set[str],
    property_ids: set[str],
    latest_label_at: datetime,
) -> tuple[str, datetime, dict[str, dict[str, Any]]]:
    if adjudication.get("dataset_id") != dataset_id:
        raise EvaluationError("Adjudication dataset_id does not match the benchmark dataset")
    adjudicator_id = adjudication.get("adjudicator_id")
    if not isinstance(adjudicator_id, str) or not adjudicator_id.strip():
        raise EvaluationError("Adjudication must identify the human adjudicator")
    adjudicated_at = _timestamp(adjudication.get("adjudicated_at"), "adjudication.adjudicated_at")
    if adjudicated_at <= latest_label_at:
        raise EvaluationError("Adjudication must be timestamped after both independent label files")
    entries = adjudication.get("requests")
    if not isinstance(entries, dict) or set(entries) != request_ids:
        raise EvaluationError("Adjudication must provide a decision for every benchmark request and no others")
    normalized = {}
    for request_id, entry in entries.items():
        if not isinstance(entry, dict):
            raise EvaluationError(f"Adjudication for {request_id} must be an object")
        relevant = entry.get("relevant_property_ids")
        top_choice = entry.get("top_choice_property_id")
        note = entry.get("note", "")
        if not isinstance(relevant, list) or not 1 <= len(relevant) <= TOP_K:
            raise EvaluationError(f"Adjudication for {request_id} must have between 1 and {TOP_K} relevant properties")
        if any(not isinstance(property_id, str) for property_id in relevant):
            raise EvaluationError(f"Adjudication for {request_id} has invalid property IDs")
        if len(set(relevant)) != len(relevant) or not set(relevant) <= property_ids:
            raise EvaluationError(f"Adjudication for {request_id} has duplicate or unknown property IDs")
        if not isinstance(top_choice, str) or top_choice not in relevant:
            raise EvaluationError(f"Adjudication top choice for {request_id} must be one of its relevant properties")
        if not isinstance(note, str):
            raise EvaluationError(f"Adjudication note for {request_id} must be text")
        normalized[request_id] = {
            "relevant_property_ids": relevant,
            "top_choice_property_id": top_choice,
            "note": note.strip(),
        }
    return adjudicator_id.strip(), adjudicated_at, normalized


def _load_system_run(
    source: Path | dict[str, Any],
    expected_config: str,
    dataset_id: str,
    request_ids: set[str],
    property_ids: set[str],
    latest_label_at: datetime,
) -> tuple[datetime, dict[str, list[str]]]:
    run = _read_json(source) if isinstance(source, Path) else source
    source_name = str(source) if isinstance(source, Path) else expected_config
    if run.get("dataset_id") != dataset_id:
        raise EvaluationError(f"{source_name} dataset_id does not match the benchmark dataset")
    if run.get("config") != expected_config:
        raise EvaluationError(f"{source_name} must declare config={expected_config!r}")
    started_at = _timestamp(run.get("run_started_at"), f"{source_name}.run_started_at")
    if started_at <= latest_label_at:
        raise EvaluationError(f"{source_name} started before independent labels and adjudication were completed")
    rankings = run.get("rankings")
    if not isinstance(rankings, dict) or set(rankings) != request_ids:
        raise EvaluationError(f"{source_name} must provide a ranking for every benchmark request and no others")
    normalized = {}
    for request_id, ranking in rankings.items():
        if not isinstance(ranking, list) or len(ranking) < TOP_K or len(ranking) > len(property_ids):
            raise EvaluationError(
                f"{source_name} must rank between {TOP_K} and {len(property_ids)} properties for {request_id}"
            )
        if any(not isinstance(property_id, str) for property_id in ranking):
            raise EvaluationError(f"{source_name} has invalid property IDs for {request_id}")
        if len(set(ranking)) != len(ranking) or not set(ranking) <= property_ids:
            raise EvaluationError(f"{source_name} has duplicate or unknown property IDs for {request_id}")
        normalized[request_id] = ranking
    return started_at, normalized


def _score_request(ranking: list[str], relevant: list[str], top_choice: str, miss_rank: int) -> dict[str, float | int]:
    """`miss_rank` is the rank given when the top choice is not in the ranking. It is the same number for every
    configuration (pool size + 1): if it depended on how long each system's list happened to be, a system that returns
    200 properties would be punished far more for a miss than one that returns 10, and mean ranks could not be compared."""
    returned = ranking[:TOP_K]
    hits = len(set(returned) & set(relevant))
    try:
        top_choice_rank = ranking.index(top_choice) + 1
        missed = 0
    except ValueError:
        top_choice_rank = miss_rank
        missed = 1
    return {
        "precision_at_10": hits / TOP_K,
        "recall_at_10": hits / len(relevant),
        "mean_rank_of_top_choice": top_choice_rank,
        "top_choice_missed": missed,
    }


def _average_metrics(rows: list[dict[str, Any]]) -> dict[str, float]:
    if not rows:
        raise EvaluationError("Cannot calculate metrics for an empty request set")
    return {
        metric: sum(float(row[metric]) for row in rows) / len(rows)
        for metric in ("precision_at_10", "recall_at_10", "mean_rank_of_top_choice", "top_choice_miss_rate")
    }


def evaluate(
    property_pool: dict[str, Any],
    request_set: dict[str, Any],
    reviewer_a: dict[str, Any],
    reviewer_b: dict[str, Any],
    adjudication: dict[str, Any],
    system_runs: dict[str, dict[str, Any]],
    now: datetime | None = None,
) -> dict[str, Any]:
    dataset_id, properties, requests = _validate_dataset(property_pool, request_set)
    request_ids = {request["request_id"] for request in requests}
    property_ids = {property["property_id"] for property in properties}
    reviewer_a_id, reviewer_a_at, reviewer_a_rankings = _validate_reviewer(
        reviewer_a, "reviewer_a", dataset_id, request_ids, property_ids
    )
    reviewer_b_id, reviewer_b_at, reviewer_b_rankings = _validate_reviewer(
        reviewer_b, "reviewer_b", dataset_id, request_ids, property_ids
    )
    if reviewer_a_id == reviewer_b_id:
        raise EvaluationError("Independent labels must have two distinct labeler IDs")
    latest_label_at = max(reviewer_a_at, reviewer_b_at)
    adjudicator_id, adjudicated_at, adjudicated = _validate_adjudication(
        adjudication, dataset_id, request_ids, property_ids, latest_label_at
    )
    clock = now or datetime.now(UTC)
    if clock.tzinfo is None or clock.utcoffset() is None:
        raise EvaluationError("Evaluation clock must include a timezone")
    clock = clock.astimezone(UTC)
    if adjudicated_at > clock:
        raise EvaluationError("Adjudication timestamp cannot be in the future")

    miss_rank = len(property_ids) + 1
    latest_required_label_at = adjudicated_at
    request_by_id = {request["request_id"]: request for request in requests}
    config_rankings = {}
    config_run_times = {}
    for config in SYSTEM_CONFIGS:
        if config not in system_runs:
            raise EvaluationError(f"Missing system run for required configuration {config!r}")
        started_at, rankings = _load_system_run(
            system_runs[config], config, dataset_id, request_ids, property_ids, latest_required_label_at
        )
        if started_at > clock:
            raise EvaluationError(f"The {config} run timestamp cannot be in the future")
        config_rankings[config] = rankings
        config_run_times[config] = started_at

    rows_by_config: dict[str, list[dict[str, Any]]] = defaultdict(list)
    category_by_config: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    request_metrics = []
    disagreements = []
    for request_id in sorted(request_ids):
        result = adjudicated[request_id]
        relevant = result["relevant_property_ids"]
        top_choice = result["top_choice_property_id"]
        label_a = reviewer_a_rankings[request_id]
        label_b = reviewer_b_rankings[request_id]
        selection_disagreements = sorted(set(label_a) ^ set(label_b))
        rank_disagreements = [
            {"rank": rank, "reviewer_a": property_a, "reviewer_b": property_b}
            for rank, (property_a, property_b) in enumerate(zip(label_a, label_b, strict=True), start=1)
            if property_a != property_b
        ]
        if (selection_disagreements or rank_disagreements) and not result["note"]:
            raise EvaluationError(f"Adjudication for {request_id} must explain the reviewers' disagreement")
        disagreements.append(
            {
                "request_id": request_id,
                "selection_property_ids": selection_disagreements,
                "selection_count": len(selection_disagreements),
                "rank_disagreements": rank_disagreements,
                "rank_disagreement_count": len(rank_disagreements),
            }
        )

        human_scores = [
            _score_request(label_a, relevant, top_choice, miss_rank),
            _score_request(label_b, relevant, top_choice, miss_rank),
        ]
        human_row = {
            metric: sum(float(score[metric]) for score in human_scores) / len(human_scores)
            for metric in ("precision_at_10", "recall_at_10", "mean_rank_of_top_choice")
        }
        human_row["top_choice_miss_rate"] = sum(int(score["top_choice_missed"]) for score in human_scores) / len(
            human_scores
        )
        request = request_by_id[request_id]
        human_row.update({"config": "human_ceiling", "request_id": request_id, "category": request["category"]})
        rows_by_config["human_ceiling"].append(human_row)
        category_by_config["human_ceiling"][request["category"]].append(human_row)
        request_metrics.append(human_row.copy())

        for config in SYSTEM_CONFIGS:
            score = _score_request(config_rankings[config][request_id], relevant, top_choice, miss_rank)
            row = {
                "config": config,
                "request_id": request_id,
                "category": request["category"],
                "precision_at_10": score["precision_at_10"],
                "recall_at_10": score["recall_at_10"],
                "mean_rank_of_top_choice": score["mean_rank_of_top_choice"],
                "top_choice_miss_rate": score["top_choice_missed"],
            }
            rows_by_config[config].append(row)
            category_by_config[config][request["category"]].append(row)
            request_metrics.append(row)

    summary_rows = []
    for config, rows in rows_by_config.items():
        summary_rows.append({"config": config, "category": "overall", "request_count": len(rows), **_average_metrics(rows)})
        for category, category_rows in sorted(category_by_config[config].items()):
            summary_rows.append(
                {
                    "config": config,
                    "category": category,
                    "request_count": len(category_rows),
                    **_average_metrics(category_rows),
                }
            )
    generated_at = clock
    return {
        "schema_version": 1,
        "dataset_id": dataset_id,
        "generated_at": generated_at.isoformat(),
        "labelers": {
            "reviewer_a": {"labeler_id": reviewer_a_id, "labeled_at": reviewer_a_at.isoformat()},
            "reviewer_b": {"labeler_id": reviewer_b_id, "labeled_at": reviewer_b_at.isoformat()},
            "adjudicator": {"adjudicator_id": adjudicator_id, "adjudicated_at": adjudicated_at.isoformat()},
        },
        "system_run_started_at": {config: started_at.isoformat() for config, started_at in config_run_times.items()},
        "disagreements": disagreements,
        "summary": summary_rows,
        "request_metrics": request_metrics,
        "labels": {
            "reviewer_a_rankings": reviewer_a_rankings,
            "reviewer_b_rankings": reviewer_b_rankings,
            "adjudicated": adjudicated,
        },
    }


def _write_results(result: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "metrics.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    columns = (
        "config",
        "category",
        "request_count",
        "precision_at_10",
        "recall_at_10",
        "mean_rank_of_top_choice",
        "top_choice_miss_rate",
    )
    with (output_dir / "metrics.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(result["summary"])


def _persist_to_mongo(result: dict[str, Any], requests: list[dict[str, Any]]) -> None:
    try:
        from pymongo import MongoClient
    except ImportError as exc:
        raise EvaluationError("Mongo persistence requires the declared pymongo development dependency") from exc

    mongo_url = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27017")
    mongo_db = os.getenv("MONGO_DB", "rental_mongo")
    run_id = str(uuid.uuid4())
    with MongoClient(mongo_url, serverSelectionTimeoutMS=2000) as client:
        client.admin.command("ping")
        db = client[mongo_db]
        eval_requests = db["eval_requests"]
        eval_runs = db["eval_runs"]
        eval_requests.create_index("request_id", unique=True)
        eval_runs.create_index([("config", 1), ("request_id", 1)], unique=True)
        for request in requests:
            eval_requests.replace_one(
                {"request_id": request["request_id"]},
                {
                    **request,
                    "dataset_id": result["dataset_id"],
                    "reviewers": result["labelers"],
                    "reviewer_a_top_ten": result["labels"]["reviewer_a_rankings"][request["request_id"]],
                    "reviewer_b_top_ten": result["labels"]["reviewer_b_rankings"][request["request_id"]],
                    "adjudication": result["labels"]["adjudicated"][request["request_id"]],
                },
                upsert=True,
            )
        for row in result["request_metrics"]:
            eval_runs.replace_one(
                {"config": row["config"], "request_id": row["request_id"]},
                {
                    **row,
                    "dataset_id": result["dataset_id"],
                    "run_id": run_id,
                    "generated_at": result["generated_at"],
                },
                upsert=True,
            )
        debate_summary = next(
            row for row in result["summary"] if row["config"] == "full_debate_with_auditor" and row["category"] == "overall"
        )
        eval_runs.insert_one(
            {
                **debate_summary,
                "config": "benchmark_summary",
                "request_id": run_id,
                "dataset_id": result["dataset_id"],
                "run_id": run_id,
                "generated_at": result["generated_at"],
                "configurations": result["summary"],
            }
        )


def run_from_files(
    data_dir: Path,
    labels_dir: Path,
    runs_dir: Path,
    output_dir: Path,
    persist_mongo: bool = False,
) -> dict[str, Any]:
    property_pool = _read_json(data_dir / "property_pool.json")
    request_set = _read_json(data_dir / "requests.json")
    reviewer_a = _read_json(labels_dir / "reviewer_a.json")
    reviewer_b = _read_json(labels_dir / "reviewer_b.json")
    adjudication = _read_json(labels_dir / "adjudication.json")
    system_runs = {config: _read_json(runs_dir / f"{config}.json") for config in SYSTEM_CONFIGS}
    requests = request_set.get("requests")
    result = evaluate(property_pool, request_set, reviewer_a, reviewer_b, adjudication, system_runs)
    _write_results(result, output_dir)
    if persist_mongo:
        _persist_to_mongo(result, requests)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate benchmark system rankings against adjudicated human labels.")
    parser.add_argument("--data-dir", type=Path, default=Path(__file__).resolve().parent / "data")
    parser.add_argument("--labels-dir", type=Path, default=Path(__file__).resolve().parent / "labels")
    parser.add_argument("--runs-dir", type=Path, default=Path(__file__).resolve().parent / "raw-runs")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent / "results")
    parser.add_argument("--persist-mongo", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = run_from_files(args.data_dir, args.labels_dir, args.runs_dir, args.output_dir, args.persist_mongo)
    except EvaluationError as exc:
        print(f"Evaluation blocked: {exc}", file=sys.stderr)
        return 2
    print(f"Evaluation complete for {result['dataset_id']}: {args.output_dir / 'metrics.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
