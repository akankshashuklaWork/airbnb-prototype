from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from app.agents.chair_decision import consolidated_ranking
from app.harness import benchmark_run
from app.harness.benchmark_run import baseline_ranking, debate_order, filters_met, latency_ms, rankings, write_runs
from test_concurrent_debates import run_concurrent_debates, scenario

ITEM = {"property_id": "P-0001", "city": "San Jose", "state": "CA", "neighborhood": "Downtown",
        "property_type": "APARTMENT", "nightly_price": 48.46, "rating": 2.9, "review_count": 28, "max_guests": 1,
        "amenities": ["heating", "wifi"], "outdoor_access": True}


def test_filters_met_counts_budget_each_required_amenity_and_minimum_rating():
    requirements = {"max_price_per_night": 50, "required_amenities": ["wifi", "kitchen"], "min_rating": 3.0}
    assert filters_met(ITEM, requirements) == 2
    assert filters_met({**ITEM, "rating": 3.0, "amenities": ["wifi", "kitchen"]}, requirements) == 4
    assert filters_met({**ITEM, "nightly_price": 50.01}, {"max_price_per_night": 50}) == 0
    assert filters_met({**ITEM, "nightly_price": 50}, {"max_price_per_night": 50}) == 1


def test_baseline_ranks_by_filters_met_and_keeps_the_search_order_for_ties():
    pool = {"requirements": {"max_price_per_night": 100, "required_amenities": ["wifi"]},
            "properties": [{"property_id": "a", "nightly_price": 150, "amenities": ["wifi"], "rating": 5},
                           {"property_id": "b", "nightly_price": 90, "amenities": [], "rating": 4},
                           {"property_id": "c", "nightly_price": 80, "amenities": ["wifi"], "rating": 3},
                           {"property_id": "d", "nightly_price": 95, "amenities": [], "rating": 2}]}
    assert baseline_ranking(pool) == ["c", "a", "b", "d"]


def test_debate_order_puts_the_decision_first_then_the_merged_ranking_without_repeats():
    opinions = {"matcher": {"ranking": [{"property_id": "x", "score": 0.9}, {"property_id": "y", "score": 0.5},
                                        {"property_id": "z", "score": 0.4}]}}
    assert debate_order({"recommended_property_id": "z", "runner_up_property_id": "x"}, opinions) == ["z", "x", "y"]
    assert debate_order({"recommended_property_id": None, "runner_up_property_id": None}, opinions) == ["x", "y", "z"]


def test_latency_is_measured_from_the_stored_state_history():
    task = {"state_history": [{"state": "WAITING", "at": "2026-11-30T08:25:30.825Z"},
                              {"state": "AWAITING_APPROVAL", "at": "2026-11-30T08:25:31.008Z"}]}
    assert latency_ms(task) == 183.0
    assert latency_ms({"state_history": task["state_history"][:1]}) is None


@pytest.fixture(scope="module")
def debate():
    tasks, pools, features = scenario(datetime.now(UTC))
    world, _ = run_concurrent_debates(tasks[:1], pools[:1], features)
    return pools[0], sorted(world.rows, key=lambda row: row["seq"])


def test_rankings_of_a_real_in_process_debate(debate):
    pool, rows = debate
    built = rankings(pool, rows)
    final = next(row["payload"] for row in rows if row["event_type"] == "ai.results.final")
    matcher = next(row["payload"] for row in rows
                   if row["event_type"] == "debate.round.0.opinion" and row["payload"]["agent"] == "matcher")
    assert built["replay_matches_stored"] is True
    assert built["rankings"]["single_agent_matching"] == [row["property_id"] for row in matcher["ranking"]]
    assert built["rankings"]["full_debate_with_auditor"][0] == final["recommended_property_id"]
    opinions = {row["payload"]["agent"]: row["payload"] for row in rows
                if row["event_type"] == "debate.round.0.opinion"}
    merged = {row["property_id"] for row in consolidated_ranking(opinions)}
    for config in ("full_debate_with_auditor", "full_debate_without_auditor"):
        assert set(built["rankings"][config]) == merged
    assert built["rankings"]["filter_count_baseline"] == baseline_ranking(pool)
    assert set(built["opinions"]) == {"matcher", "risk", "value"}


def test_write_runs_produces_one_file_per_configuration_in_the_runner_format(tmp_path):
    entries = [{"request_id": "R-001", "rankings": {config: ["P-0001"] for config in benchmark_run.CONFIGS}},
               {"request_id": "R-002", "error": "debate ended in state 'TIMED_OUT'"}]
    write_runs(tmp_path, "dataset", "2026-12-01T00:00:00Z", entries, "trial")
    for config in benchmark_run.CONFIGS:
        run = json.loads((tmp_path / f"{config}.json").read_text())
        assert run == {"dataset_id": "dataset", "config": config, "run_started_at": "2026-12-01T00:00:00Z",
                       "rankings": {"R-001": ["P-0001"]}}
    log = json.loads((tmp_path / "run-log.json").read_text())
    assert (log["requests"], log["errors"], log["label"]) == (2, 1, "trial")


def test_raw_runs_folder_is_refused_until_the_adjudication_exists(tmp_path, monkeypatch):
    monkeypatch.setattr(benchmark_run, "ADJUDICATION", tmp_path / "adjudication.json")
    with pytest.raises(SystemExit, match="adjudication"):
        benchmark_run.check_output(benchmark_run.RAW_RUNS)
    benchmark_run.check_output(tmp_path / "elsewhere")
    (tmp_path / "adjudication.json").write_text("{}")
    benchmark_run.check_output(benchmark_run.RAW_RUNS)


def test_the_requests_file_path_points_at_the_repository_file():
    assert benchmark_run.REQUESTS_FILE.exists()
