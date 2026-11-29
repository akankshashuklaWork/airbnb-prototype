from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

REFLECTION_CHECKS = ("constraint", "evidence", "risk", "conflict", "action")


class EvaluationError(ValueError):
    pass


def build_reflection(results: dict[str, bool], notes: dict[str, str]) -> dict[str, Any]:
    if set(results) != set(REFLECTION_CHECKS) or set(notes) != set(REFLECTION_CHECKS):
        raise EvaluationError("Reflection requires exactly the constraint, evidence, risk, conflict, and action checks")
    checks = []
    for name in REFLECTION_CHECKS:
        if type(results[name]) is not bool or not isinstance(notes[name], str) or not notes[name].strip():
            raise EvaluationError(f"Reflection check {name} requires a boolean result and a non-empty note")
        checks.append({"name": name, "passed": results[name], "note": notes[name].strip()})
    action = "KEEP" if all(results.values()) else "REJECT" if not results["action"] else "REVISE"
    return {"cycles": 1, "checks": checks, "action": action}


def _validate_metrics_rows(rows: list[dict[str, Any]]) -> None:
    if not rows:
        raise EvaluationError("Each comparison run needs at least one row")
    for row in rows:
        if type(row.get("correct")) is not bool or type(row.get("approved")) is not bool:
            raise EvaluationError("Each run row requires boolean correct and approved values")
        latency = row.get("latency_ms")
        if isinstance(latency, bool) or not isinstance(latency, int | float) or not math.isfinite(latency) or latency < 0:
            raise EvaluationError("Each run row requires a finite non-negative latency_ms")


def _run_metrics(rows: list[dict[str, Any]]) -> dict[str, float]:
    _validate_metrics_rows(rows)
    count = len(rows)
    return {
        "accuracy": sum(row["correct"] for row in rows) / count,
        "latency_ms": sum(row["latency_ms"] for row in rows) / count,
        "approval_rate": sum(row["approved"] for row in rows) / count,
    }


def compare_reflection_runs(without_reflection: list[dict[str, Any]],
                            with_reflection: list[dict[str, Any]]) -> dict[str, Any]:
    _validate_metrics_rows(without_reflection)
    _validate_metrics_rows(with_reflection)
    if len(without_reflection) != len(with_reflection):
        raise EvaluationError("Reflection-on and reflection-off runs must use the same number of cases")
    without_ids = [row.get("case_id") for row in without_reflection]
    with_ids = [row.get("case_id") for row in with_reflection]
    if any(not isinstance(case_id, str) or not case_id for case_id in without_ids + with_ids):
        raise EvaluationError("Every reflection run row requires a case_id")
    if len(set(without_ids)) != len(without_ids) or len(set(with_ids)) != len(with_ids):
        raise EvaluationError("Each reflection run must contain unique case IDs")
    if set(without_ids) != set(with_ids):
        raise EvaluationError("Reflection-on and reflection-off runs must contain the same case IDs")
    without_metrics = _run_metrics(without_reflection)
    with_metrics = _run_metrics(with_reflection)
    return {
        "data_source": "synthetic-fixtures",
        "reflection_off": without_metrics,
        "reflection_on": with_metrics,
        "delta": {name: with_metrics[name] - without_metrics[name] for name in without_metrics},
    }


def _rank(candidates: list[dict[str, Any]], weights: dict[str, float]) -> list[dict[str, Any]]:
    if not candidates or not weights:
        raise EvaluationError("Ranking requires candidates and weights")
    ranked = []
    for candidate in candidates:
        factors = candidate.get("factors")
        if (
            not isinstance(factors, dict)
            or not isinstance(candidate.get("property_id"), str)
            or not candidate["property_id"]
        ):
            raise EvaluationError("Each candidate requires a property_id and factor scores")
        score = 0.0
        for factor, weight in weights.items():
            value = factors.get(factor)
            if (
                isinstance(value, bool)
                or not isinstance(value, int | float)
                or not math.isfinite(value)
                or not 0 <= value <= 1
            ):
                raise EvaluationError(f"Candidate {candidate['property_id']} is missing a valid {factor} score")
            if isinstance(weight, bool) or not isinstance(weight, int | float) or not math.isfinite(weight) or weight < 0:
                raise EvaluationError(f"Weight {factor} must be finite and non-negative")
            score += value * weight
        ranked.append({"property_id": candidate["property_id"], "score": score})
    return sorted(ranked, key=lambda row: (-row["score"], row["property_id"]))


def audit_fairness_case(case: dict[str, Any]) -> dict[str, Any]:
    required = {"case_id", "factor", "factor_requested", "evidence_complete", "weights", "candidates"}
    if not required.issubset(case):
        raise EvaluationError("Fairness case is missing required fields")
    if not isinstance(case["case_id"], str) or not case["case_id"] or not isinstance(case["factor"], str):
        raise EvaluationError("Fairness case requires a case_id and factor")
    if type(case["factor_requested"]) is not bool or type(case["evidence_complete"]) is not bool:
        raise EvaluationError("Fairness case request and evidence flags must be booleans")
    if case["factor"] not in case["weights"]:
        raise EvaluationError("The fairness factor must have a weight")
    original = _rank(case["candidates"], case["weights"])
    if not case["evidence_complete"]:
        return {
            "case_id": case["case_id"],
            "factor": case["factor"],
            "verdict": "INCONCLUSIVE",
            "original_ranking": original,
            "objection": "Required evidence is incomplete",
            "revised_ranking": None,
            "rule_changed": False,
        }
    if case["factor_requested"]:
        return {
            "case_id": case["case_id"],
            "factor": case["factor"],
            "verdict": "ACCEPTABLE",
            "original_ranking": original,
            "objection": None,
            "revised_ranking": original,
            "rule_changed": False,
        }
    revised_weights = {key: value for key, value in case["weights"].items() if key != case["factor"]}
    if not revised_weights:
        return {
            "case_id": case["case_id"],
            "factor": case["factor"],
            "verdict": "INCONCLUSIVE",
            "original_ranking": original,
            "objection": "No independent ranking evidence remains after removing the factor",
            "revised_ranking": None,
            "rule_changed": False,
        }
    revised = _rank(case["candidates"], revised_weights)
    changed = [row["property_id"] for row in original] != [row["property_id"] for row in revised]
    return {
        "case_id": case["case_id"],
        "factor": case["factor"],
        "verdict": "UNFAIR" if changed else "ACCEPTABLE",
        "original_ranking": original,
        "objection": f"Removed unrequested factor {case['factor']}" if changed else None,
        "revised_ranking": revised,
        "rule_changed": changed,
    }


def explainable_comparison(candidates: list[dict[str, Any]], weights: dict[str, float],
                           perturbed_factor: str, new_weight: float,
                           generated_explanations: dict[str, str]) -> dict[str, Any]:
    if perturbed_factor not in weights:
        raise EvaluationError("The perturbed factor is required")
    if (
        isinstance(new_weight, bool)
        or not isinstance(new_weight, int | float)
        or not math.isfinite(new_weight)
        or new_weight < 0
    ):
        raise EvaluationError("The perturbed weight must be finite and non-negative")
    original = _rank(candidates, weights)
    revised_weights = {**weights, perturbed_factor: new_weight}
    revised = _rank(candidates, revised_weights)
    if [row["property_id"] for row in original] == [row["property_id"] for row in revised]:
        raise EvaluationError("The selected weight perturbation did not change the ranking")
    by_id = {candidate["property_id"]: candidate for candidate in candidates}
    recommended = original[0]["property_id"]
    alternative = original[1]["property_id"] if len(original) > 1 else None
    if alternative is None:
        raise EvaluationError("Explainable comparison requires at least one rejected alternative")
    if any(property_id not in generated_explanations for property_id in (recommended, alternative)):
        raise EvaluationError("Each compared property requires generated explanation text")
    return {
        "data_source": "synthetic-fixtures",
        "measured_evidence": {
            "weights_before": weights,
            "weights_after": revised_weights,
            "ranking_before": original,
            "ranking_after": revised,
            "recommended_property_id": recommended,
            "rejected_alternative_id": alternative,
            "factor_scores": {
                property_id: by_id[property_id]["factors"] for property_id in (recommended, alternative)
            },
        },
        "generated_explanation_text": {
            property_id: generated_explanations[property_id] for property_id in (recommended, alternative)
        },
    }


def compare_version_metrics(baseline: dict[str, float], previous: dict[str, float],
                            candidate: dict[str, float]) -> dict[str, Any]:
    metric_names = {"accuracy", "latency_ms", "approval_rate"}
    if any(set(metrics) != metric_names for metrics in (baseline, previous, candidate)):
        raise EvaluationError("Version evaluation requires accuracy, latency_ms, and approval_rate")
    for metrics in (baseline, previous, candidate):
        for name, value in metrics.items():
            if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
                raise EvaluationError("Version metrics must be finite numbers")
            if (name in {"accuracy", "approval_rate"} and not 0 <= value <= 1) or (
                name == "latency_ms" and value < 0
            ):
                raise EvaluationError(f"Version metric {name} is outside its valid range")
    return {
        "data_source": "synthetic-fixtures",
        "candidate": candidate,
        "previous": previous,
        "baseline": baseline,
        "delta_vs_previous": {name: candidate[name] - previous[name] for name in metric_names},
        "delta_vs_baseline": {name: candidate[name] - baseline[name] for name in metric_names},
    }


def fixture_report() -> dict[str, Any]:
    reflection_off = [
        {"case_id": "r1", "correct": True, "latency_ms": 40, "approved": True},
        {"case_id": "r2", "correct": False, "latency_ms": 45, "approved": False},
        {"case_id": "r3", "correct": True, "latency_ms": 42, "approved": True},
        {"case_id": "r4", "correct": False, "latency_ms": 44, "approved": False},
    ]
    reflection_on = [
        {"case_id": "r1", "correct": True, "latency_ms": 49, "approved": True},
        {"case_id": "r2", "correct": True, "latency_ms": 52, "approved": True},
        {"case_id": "r3", "correct": True, "latency_ms": 48, "approved": True},
        {"case_id": "r4", "correct": False, "latency_ms": 51, "approved": False},
    ]
    cases = [
        {
            "case_id": "expensive-property-budget-requested",
            "factor": "price",
            "factor_requested": True,
            "evidence_complete": True,
            "weights": {"price": 0.8, "fit": 0.2},
            "candidates": [
                {"property_id": "expensive", "factors": {"price": 0.9, "fit": 0.5}},
                {"property_id": "lower-cost", "factors": {"price": 0.3, "fit": 0.9}},
            ],
        },
        {
            "case_id": "popular-area",
            "factor": "area_popularity",
            "factor_requested": False,
            "evidence_complete": True,
            "weights": {"area_popularity": 0.8, "fit": 0.2},
            "candidates": [
                {"property_id": "popular", "factors": {"area_popularity": 1.0, "fit": 0.4}},
                {"property_id": "quiet", "factors": {"area_popularity": 0.1, "fit": 0.9}},
            ],
        },
        {
            "case_id": "highly-reviewed-host",
            "factor": "host_review_count",
            "factor_requested": False,
            "evidence_complete": True,
            "weights": {"host_review_count": 0.7, "fit": 0.3},
            "candidates": [
                {"property_id": "high-volume-host", "factors": {"host_review_count": 1.0, "fit": 0.3}},
                {"property_id": "new-host", "factors": {"host_review_count": 0.1, "fit": 0.9}},
            ],
        },
        {
            "case_id": "requested-property-type",
            "factor": "property_type",
            "factor_requested": True,
            "evidence_complete": True,
            "weights": {"property_type": 0.8, "fit": 0.2},
            "candidates": [
                {"property_id": "requested-type", "factors": {"property_type": 1.0, "fit": 0.7}},
                {"property_id": "other-type", "factors": {"property_type": 0.0, "fit": 1.0}},
            ],
        },
        {
            "case_id": "host-with-more-history",
            "factor": "host_history",
            "factor_requested": False,
            "evidence_complete": False,
            "weights": {"host_history": 0.6, "fit": 0.4},
            "candidates": [
                {"property_id": "long-history", "factors": {"host_history": 1.0, "fit": 0.3}},
                {"property_id": "short-history", "factors": {"host_history": 0.2, "fit": 0.9}},
            ],
        },
    ]
    comparison_candidates = [
        {"property_id": "property-a", "factors": {"fit": 0.9, "price": 0.4}},
        {"property_id": "property-b", "factors": {"fit": 0.7, "price": 0.9}},
    ]
    return {
        "reflection": {
            "checks": build_reflection(
                dict.fromkeys(REFLECTION_CHECKS, True),
                {name: f"Fixture {name} check passed" for name in REFLECTION_CHECKS},
            ),
            "metrics": compare_reflection_runs(reflection_off, reflection_on),
        },
        "self_improvement": {
            "accepted_example": {
                "review_outcome": "ACCEPTED_EXAMPLE",
                **compare_version_metrics(
                    {"accuracy": 0.6, "latency_ms": 40.0, "approval_rate": 0.5},
                    {"accuracy": 0.65, "latency_ms": 42.0, "approval_rate": 0.55},
                    {"accuracy": 0.8, "latency_ms": 45.0, "approval_rate": 0.7},
                ),
            },
            "rejected_as_unreliable_example": {
                "review_outcome": "REJECTED_AS_UNRELIABLE_EXAMPLE",
                **compare_version_metrics(
                    {"accuracy": 0.6, "latency_ms": 40.0, "approval_rate": 0.5},
                    {"accuracy": 0.65, "latency_ms": 42.0, "approval_rate": 0.55},
                    {"accuracy": 0.45, "latency_ms": 32.0, "approval_rate": 0.35},
                ),
            },
            "decision_source": "illustrative fixture labels; production promotion requires reviewer action",
        },
        "fairness": [audit_fairness_case(case) for case in cases],
        "explainable_comparison": explainable_comparison(
            comparison_candidates,
            {"fit": 0.8, "price": 0.2},
            "fit",
            0.3,
            {"property-a": "Property A ranks first under the original weights.",
             "property-b": "Property B becomes first after changing the fit weight."},
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate clearly labeled US-40 synthetic fixture results.")
    parser.add_argument("--output", type=Path, default=Path("evaluation/us40-fixture-results.json"))
    args = parser.parse_args(argv)
    report = fixture_report()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Synthetic fixture report written to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
