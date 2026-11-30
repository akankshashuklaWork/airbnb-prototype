from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from evaluation.generate_dataset import dataset_id_for, generate_dataset, generate_properties, generate_requests
from evaluation.runner import SYSTEM_CONFIGS, EvaluationError, evaluate, run_from_files

NOW = datetime(2026, 11, 26, 22, 0, tzinfo=UTC)


def _inputs():
    properties = generate_properties()
    requests = generate_requests()
    dataset_id = dataset_id_for(properties, requests)
    property_ids = [item["property_id"] for item in properties]
    request_ids = [item["request_id"] for item in requests]
    reviewer_a = {
        "dataset_id": dataset_id,
        "labeler_id": "reviewer-a",
        "labeled_at": "2026-11-26T20:00:00Z",
        "rankings": {request_id: property_ids[:10] for request_id in request_ids},
    }
    reviewer_b = {
        "dataset_id": dataset_id,
        "labeler_id": "reviewer-b",
        "labeled_at": "2026-11-26T20:30:00Z",
        "rankings": {request_id: property_ids[5:15] for request_id in request_ids},
    }
    adjudication = {
        "dataset_id": dataset_id,
        "adjudicator_id": "adjudicator",
        "adjudicated_at": "2026-11-26T21:00:00Z",
        "requests": {
            request_id: {
                "relevant_property_ids": property_ids[:5],
                "top_choice_property_id": property_ids[0],
                "note": "The reviewers selected different properties.",
            }
            for request_id in request_ids
        },
    }
    full_ranking = {request_id: property_ids.copy() for request_id in request_ids}
    system_runs = {
        config: {
            "dataset_id": dataset_id,
            "config": config,
            "run_started_at": "2026-11-26T21:30:00Z",
            "rankings": {request_id: ranking.copy() for request_id, ranking in full_ranking.items()},
        }
        for config in SYSTEM_CONFIGS
    }
    return (
        {"schema_version": 1, "dataset_version": "us37-v1", "dataset_id": dataset_id, "properties": properties},
        {"schema_version": 1, "dataset_version": "us37-v1", "dataset_id": dataset_id, "requests": requests},
        reviewer_a,
        reviewer_b,
        adjudication,
        system_runs,
        property_ids,
    )


def test_generated_dataset_has_the_required_fixed_size_and_reproducibility(tmp_path):
    first_data = tmp_path / "first-data"
    first_templates = tmp_path / "first-templates"
    second_data = tmp_path / "second-data"
    second_templates = tmp_path / "second-templates"

    first_id = generate_dataset(first_data, first_templates)
    second_id = generate_dataset(second_data, second_templates)

    assert first_id == second_id
    properties = json.loads((first_data / "property_pool.json").read_text())
    requests = json.loads((first_data / "requests.json").read_text())
    assert len(properties["properties"]) == 200
    assert len(requests["requests"]) == 50
    assert len({request["category"] for request in requests["requests"]}) >= 4
    assert (first_data / "property_pool.json").read_bytes() == (second_data / "property_pool.json").read_bytes()
    assert (first_templates / "reviewer_a.template.json").exists()
    assert (first_templates / "reviewer_b.template.json").exists()
    assert (first_templates / "adjudication.template.json").exists()


def test_checked_in_dataset_and_label_templates_share_the_generated_dataset_id():
    evaluation_dir = Path(__file__).resolve().parents[1]
    pool = json.loads((evaluation_dir / "data/property_pool.json").read_text())
    requests = json.loads((evaluation_dir / "data/requests.json").read_text())
    expected_id = dataset_id_for(pool["properties"], requests["requests"])

    assert pool["dataset_id"] == expected_id
    assert requests["dataset_id"] == expected_id
    assert len(pool["properties"]) == 200
    assert len(requests["requests"]) == 50
    for template_name in ("reviewer_a", "reviewer_b", "adjudication"):
        template = json.loads((evaluation_dir / f"templates/{template_name}.template.json").read_text())
        assert template["dataset_id"] == expected_id


def test_evaluation_computes_system_metrics_and_independent_human_ceiling():
    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()

    result = evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)

    summary = {row["config"]: row for row in result["summary"] if row["category"] == "overall"}
    assert set(summary) == {*SYSTEM_CONFIGS, "human_ceiling"}
    assert summary["filter_count_baseline"]["precision_at_10"] == 0.5
    assert summary["filter_count_baseline"]["recall_at_10"] == 1
    assert summary["filter_count_baseline"]["mean_rank_of_top_choice"] == 1
    assert summary["human_ceiling"]["precision_at_10"] == 0.25
    assert summary["human_ceiling"]["recall_at_10"] == 0.5
    # reviewer A has the top choice at rank 1; reviewer B misses it, which costs pool size + 1 = 201: (1 + 201) / 2
    assert summary["human_ceiling"]["mean_rank_of_top_choice"] == 101
    assert result["disagreements"][0]["selection_count"] == 10
    assert result["disagreements"][0]["rank_disagreement_count"] == 10


def test_absent_top_choice_uses_rank_after_returned_list_and_counts_a_miss():
    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, property_ids = _inputs()
    short_ranking = property_ids[5:25]
    for run in system_runs.values():
        run["rankings"]["R-001"] = short_ranking

    result = evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)

    row = next(
        item
        for item in result["request_metrics"]
        if item["config"] == "filter_count_baseline" and item["request_id"] == "R-001"
    )
    assert row["mean_rank_of_top_choice"] == 201  # pool size (200) + 1, the same for every configuration
    assert row["top_choice_miss_rate"] == 1


def test_evaluation_rejects_same_labeler_and_system_runs_before_adjudication():
    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    reviewer_b["labeler_id"] = reviewer_a["labeler_id"]
    with pytest.raises(EvaluationError, match="two distinct labeler IDs"):
        evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)

    _, _, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    system_runs["filter_count_baseline"]["run_started_at"] = "2026-11-26T20:59:59Z"
    with pytest.raises(EvaluationError, match="started before independent labels and adjudication"):
        evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)


def test_adjudication_and_system_runs_must_strictly_follow_previous_stage_timestamps():
    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    adjudication["adjudicated_at"] = reviewer_b["labeled_at"]
    with pytest.raises(EvaluationError, match="after both independent label files"):
        evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)

    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    system_runs["filter_count_baseline"]["run_started_at"] = adjudication["adjudicated_at"]
    with pytest.raises(EvaluationError, match="started before independent labels and adjudication"):
        evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)


def test_evaluation_rejects_incomplete_human_labels_and_changed_dataset_content():
    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    reviewer_a["rankings"]["R-001"] = []
    with pytest.raises(EvaluationError, match="rank exactly 10"):
        evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)

    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    pool["properties"][0]["nightly_price"] += 1
    with pytest.raises(EvaluationError, match="do not match their recorded dataset_id"):
        evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)


def test_rank_order_disagreement_requires_an_adjudication_note():
    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    reviewer_b["rankings"] = {
        request_id: list(reversed(reviewer_a["rankings"][request_id])) for request_id in reviewer_a["rankings"]
    }
    for entry in adjudication["requests"].values():
        entry["note"] = ""

    with pytest.raises(EvaluationError, match="must explain the reviewers' disagreement"):
        evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)


def test_invalid_category_shape_returns_a_validation_error():
    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    requests["requests"][0]["category"] = ["not", "a", "category"]

    with pytest.raises(EvaluationError, match="at least four request categories"):
        evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)


def test_evaluation_rejects_missing_or_unknown_system_ranking_ids():
    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    system_runs["filter_count_baseline"]["rankings"].pop("R-001")
    with pytest.raises(EvaluationError, match="every benchmark request"):
        evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)

    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    system_runs["filter_count_baseline"]["rankings"]["R-001"][0] = "unknown-property"
    with pytest.raises(EvaluationError, match="duplicate or unknown property IDs"):
        evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)


def test_file_runner_writes_script_generated_tables_only_for_complete_inputs(tmp_path: Path):
    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    data_dir = tmp_path / "data"
    labels_dir = tmp_path / "labels"
    runs_dir = tmp_path / "raw-runs"
    output_dir = tmp_path / "results"
    for directory in (data_dir, labels_dir, runs_dir):
        directory.mkdir()
    (data_dir / "property_pool.json").write_text(json.dumps(pool))
    (data_dir / "requests.json").write_text(json.dumps(requests))
    (labels_dir / "reviewer_a.json").write_text(json.dumps(reviewer_a))
    (labels_dir / "reviewer_b.json").write_text(json.dumps(reviewer_b))
    (labels_dir / "adjudication.json").write_text(json.dumps(adjudication))
    for config, run in system_runs.items():
        (runs_dir / f"{config}.json").write_text(json.dumps(run))

    result = run_from_files(data_dir, labels_dir, runs_dir, output_dir)

    csv_report = (output_dir / "metrics.csv").read_text()
    json_report = json.loads((output_dir / "metrics.json").read_text())
    assert result["dataset_id"] == pool["dataset_id"]
    assert "human_ceiling,overall,50," in csv_report
    assert json_report["summary"] == result["summary"]


def test_a_missed_top_choice_costs_the_same_whether_the_system_returned_20_properties_or_199():
    """Before: the penalty was len(ranking) + 1, so a system that listed 199 properties was punished 200 for a miss and one
    that listed 20 only 21, and their mean ranks could not be compared."""
    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    all_ids = [item["property_id"] for item in pool["properties"]]
    request_id = requests["requests"][0]["request_id"]
    top_choice = adjudication["requests"][request_id]["top_choice_property_id"]
    without_it = [property_id for property_id in all_ids if property_id != top_choice]
    system_runs["filter_count_baseline"]["rankings"][request_id] = without_it[:20]
    system_runs["single_agent_matching"]["rankings"][request_id] = without_it  # 199 long

    result = evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)

    ranks = {
        item["config"]: item["mean_rank_of_top_choice"]
        for item in result["request_metrics"]
        if item["request_id"] == request_id
    }
    assert ranks["filter_count_baseline"] == ranks["single_agent_matching"] == 201


def test_a_system_that_returns_fewer_than_ten_properties_is_scored_with_the_empty_places_as_misses():
    pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, _ = _inputs()
    request_id = requests["requests"][0]["request_id"]
    label = adjudication["requests"][request_id]
    relevant, top_choice = label["relevant_property_ids"], label["top_choice_property_id"]
    others = [item["property_id"] for item in pool["properties"] if item["property_id"] not in relevant]
    system_runs["filter_count_baseline"]["rankings"][request_id] = [top_choice, others[0], others[1]]

    result = evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)

    row = next(item for item in result["request_metrics"]
               if item["config"] == "filter_count_baseline" and item["request_id"] == request_id)
    assert row["precision_at_10"] == 0.1
    assert row["recall_at_10"] == 1 / len(relevant)
    assert row["mean_rank_of_top_choice"] == 1

    system_runs["filter_count_baseline"]["rankings"][request_id] = []
    with pytest.raises(EvaluationError, match="between 1 and"):
        evaluate(pool, requests, reviewer_a, reviewer_b, adjudication, system_runs, NOW)
