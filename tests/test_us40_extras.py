import pytest

from evaluation.us40_extras import (
    REFLECTION_CHECKS,
    EvaluationError,
    audit_fairness_case,
    build_reflection,
    compare_reflection_runs,
    compare_version_metrics,
    fixture_report,
)


def test_reflection_requires_five_named_checks_and_limits_the_result_to_one_cycle():
    checks = dict.fromkeys(REFLECTION_CHECKS, True)
    notes = {name: f"{name} passed" for name in REFLECTION_CHECKS}
    result = build_reflection(checks, notes)
    assert result["cycles"] == 1
    assert [check["name"] for check in result["checks"]] == list(REFLECTION_CHECKS)
    assert result["action"] == "KEEP"
    checks["risk"] = False
    assert build_reflection(checks, notes)["action"] == "REVISE"
    with pytest.raises(EvaluationError):
        build_reflection({"constraint": True}, notes)


def test_reflection_comparison_reports_accuracy_latency_and_approval_rate():
    report = fixture_report()["reflection"]["metrics"]
    assert report["data_source"] == "synthetic-fixtures"
    assert report["reflection_off"] == {
        "accuracy": 0.5,
        "latency_ms": 42.75,
        "approval_rate": 0.5,
    }
    assert report["reflection_on"] == {
        "accuracy": 0.75,
        "latency_ms": 50.0,
        "approval_rate": 0.75,
    }
    assert report["delta"]["accuracy"] == 0.25
    with pytest.raises(EvaluationError):
        compare_reflection_runs([], [])


def test_fairness_fixtures_cover_requested_unrequested_and_missing_evidence_cases():
    cases = fixture_report()["fairness"]
    assert [case["verdict"] for case in cases] == [
        "ACCEPTABLE",
        "UNFAIR",
        "UNFAIR",
        "ACCEPTABLE",
        "INCONCLUSIVE",
    ]
    assert cases[1]["rule_changed"] is True
    assert cases[1]["original_ranking"][0]["property_id"] != cases[1]["revised_ranking"][0]["property_id"]
    assert cases[4]["revised_ranking"] is None


def test_explainable_comparison_keeps_evidence_separate_and_demonstrates_weight_change():
    report = fixture_report()["explainable_comparison"]
    evidence = report["measured_evidence"]
    assert evidence["recommended_property_id"] == "property-a"
    assert evidence["rejected_alternative_id"] == "property-b"
    assert evidence["ranking_before"][0]["property_id"] != evidence["ranking_after"][0]["property_id"]
    assert set(report) == {"data_source", "measured_evidence", "generated_explanation_text"}


def test_version_metrics_include_previous_and_baseline_without_automatic_acceptance():
    report = fixture_report()["self_improvement"]
    accepted = report["accepted_example"]
    rejected = report["rejected_as_unreliable_example"]
    assert accepted["delta_vs_previous"]["accuracy"] > 0
    assert accepted["delta_vs_baseline"]["accuracy"] > 0
    assert rejected["delta_vs_previous"]["accuracy"] < 0
    assert "reviewer action" in report["decision_source"]
    with pytest.raises(EvaluationError):
        compare_version_metrics({}, {}, {})


def test_fairness_case_requires_evidence_and_unrequested_factor_is_removed():
    result = audit_fairness_case(
        {
            "case_id": "popularity",
            "factor": "popularity",
            "factor_requested": False,
            "evidence_complete": True,
            "weights": {"popularity": 0.8, "fit": 0.2},
            "candidates": [
                {"property_id": "popular", "factors": {"popularity": 1.0, "fit": 0.4}},
                {"property_id": "relevant", "factors": {"popularity": 0.1, "fit": 0.9}},
            ],
        }
    )
    assert result["verdict"] == "UNFAIR"
    assert result["rule_changed"] is True
