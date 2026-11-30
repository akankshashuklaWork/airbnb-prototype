from __future__ import annotations

import json

import pytest
from app.harness.benchmark_run import CONFIGS
from app.harness.reflection_compare import compare, passes_check, percentile_95, reflection_mode, report

POOL = {"P-1": {"city": "Austin", "max_guests": 2, "nightly_price": 100, "amenities": ["wifi", "kitchen"]},
        "P-2": {"city": "Austin", "max_guests": 2, "nightly_price": 140, "amenities": ["wifi"]}}
CONSTRAINTS = {"city": "Austin", "guests": 2, "max_price_per_night": 120, "required_amenities": ["wifi"]}


def entry(request_id, cycles, recommended="P-0001", action="KEEP", latency=100.0):
    reflection = {"cycles": cycles, "action": action, "reason": None}
    return {"request_id": request_id, "latency_ms": latency,
            "final": {"recommended_property_id": recommended, "outcome": "CONSENSUS"},
            "opinions": {agent: {"agent_version": f"{agent}-v1", "reflection": reflection}
                         for agent in ("matcher", "risk", "value")}}


def write_run(folder, label, entries, rankings):
    folder.mkdir()
    (folder / "run-log.json").write_text(json.dumps({"label": label, "run_started_at": "2026-12-01T00:00:00Z",
                                                     "entries": entries}))
    for config in CONFIGS:
        (folder / f"{config}.json").write_text(json.dumps({"config": config, "rankings": rankings}))


def test_the_approval_check_needs_city_guests_budget_and_every_required_amenity():
    assert passes_check("P-1", CONSTRAINTS, POOL)
    assert not passes_check("P-2", CONSTRAINTS, POOL)
    assert not passes_check("P-1", {**CONSTRAINTS, "required_amenities": ["parking"]}, POOL)
    assert not passes_check("P-1", {**CONSTRAINTS, "guests": 3}, POOL)
    assert not passes_check("P-1", {**CONSTRAINTS, "city": "Denver"}, POOL)
    assert passes_check("P-1", {**CONSTRAINTS, "max_price_per_night": 100}, POOL)
    assert not passes_check(None, CONSTRAINTS, POOL)


def test_percentile_95_is_the_nearest_rank():
    assert percentile_95(list(range(1, 21))) == 19
    assert percentile_95([5.0]) == 5.0


def test_the_mode_comes_from_the_stored_reflection_cycles_and_a_mixed_run_is_refused():
    assert reflection_mode({"R-1": entry("R-1", 1), "R-2": {"request_id": "R-2", "error": "x"}}) == "on"
    assert reflection_mode({"R-1": entry("R-1", 0)}) == "off"
    with pytest.raises(SystemExit, match="mixes reflection cycles"):
        reflection_mode({"R-1": entry("R-1", 1), "R-2": entry("R-2", 0)})


def test_compare_lists_the_requests_whose_recommendation_or_ranking_changed():
    on = {"entries": {"R-1": entry("R-1", 1, "P-0001"), "R-2": entry("R-2", 1, "P-0002")},
          "runs": {config: {"rankings": {"R-1": ["P-0001"], "R-2": ["P-0002", "P-0003"]}} for config in CONFIGS}}
    off = {"entries": {"R-1": entry("R-1", 0, "P-0001"), "R-2": entry("R-2", 0, "P-0003")},
           "runs": {config: {"rankings": {"R-1": ["P-0001"], "R-2": ["P-0003", "P-0002"]}} for config in CONFIGS}}
    result = compare(on, off)
    assert result["requests_compared"] == 2 and result["recommendation_changed"] == ["R-2"]
    assert all(result["ranking_changed"][config] == ["R-2"] for config in CONFIGS)


def test_report_measures_both_runs_and_refuses_them_swapped(tmp_path):
    rankings = {"R-001": ["P-0001"]}
    write_run(tmp_path / "on", "reflection-on", [entry("R-001", 1, latency=120.0)], rankings)
    write_run(tmp_path / "off", "reflection-off", [entry("R-001", 0, latency=100.0)], rankings)
    result = report(tmp_path / "on", tmp_path / "off")
    assert result["reflection_on"]["mode"] == "on" and result["reflection_off"]["mode"] == "off"
    assert result["reflection_on"]["latency_ms"]["median"] == 120.0
    assert result["reflection_on"]["reflection_actions"]["matcher"] == {"KEEP": 1}
    assert result["reflection_on"]["approval_check"]["of"] == 1
    assert result["difference"] == {"requests_compared": 1, "recommendation_changed": [],
                                    "ranking_changed": {config: [] for config in CONFIGS}}
    with pytest.raises(SystemExit, match="reflection-off run"):
        report(tmp_path / "off", tmp_path / "on")
