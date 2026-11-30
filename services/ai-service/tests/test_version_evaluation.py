from __future__ import annotations

import json
from pathlib import Path

import pytest
from app.agents import value
from app.agents.versions import EvaluatedVersionReader, active_weights, load_evaluated_version, version_reader
from app.harness import version_compare
from app.harness.benchmark_run import CONFIGS
from app.harness.guard import ActionGuard
from app.harness.runner import Context

REPO = Path(__file__).resolve().parents[3]
V2 = {"agent": "value", "version_id": "value-v2",
      "weights": {"rating_price_ratio": 0.6, "amenity_extras": 0.2, "review_confidence": 0.2}}


class Registry:
    def __init__(self, active=None):
        self.versions = active or {}

    def active(self, agent):
        return self.versions.get(agent)


def write(tmp_path, document):
    path = tmp_path / "version.json"
    path.write_text(json.dumps(document))
    return str(path)


def test_the_committed_value_v2_file_is_a_usable_version_with_one_weight_moved():
    version = load_evaluated_version(str(REPO / "evaluation" / "versions" / "value-v2.json"), "value", value.WEIGHTS)
    assert version == V2
    moved = {name: round(version["weights"][name] - value.WEIGHTS[name], 6) for name in value.WEIGHTS}
    assert moved == {"rating_price_ratio": 0.1, "amenity_extras": -0.1, "review_confidence": 0.0}


def test_a_version_file_for_another_agent_is_ignored_and_a_bad_one_stops_the_agent(tmp_path):
    assert load_evaluated_version(write(tmp_path, V2), "matcher", {"price_fit": 1.0}) is None
    with pytest.raises(SystemExit, match="add up to 1"):
        load_evaluated_version(write(tmp_path, {**V2, "weights": {**V2["weights"], "amenity_extras": 0.3}}),
                               "value", value.WEIGHTS)
    with pytest.raises(SystemExit, match="version_id"):
        load_evaluated_version(write(tmp_path, {**V2, "version_id": ""}), "value", value.WEIGHTS)
    with pytest.raises(SystemExit, match="name its agent"):
        load_evaluated_version(write(tmp_path, {"weights": V2["weights"]}), "value", value.WEIGHTS)
    with pytest.raises(SystemExit, match="cannot be read"):
        load_evaluated_version(str(tmp_path / "missing.json"), "value", value.WEIGHTS)


def test_the_evaluated_version_replaces_only_its_own_agents_active_version():
    matcher_active = {"version_id": "matcher-v1", "weights": {}}
    reader = EvaluatedVersionReader(Registry({"value": {"version_id": "value-v1"}, "matcher": matcher_active}),
                                    V2)
    assert reader.active("value") == V2 and reader.active("matcher") == matcher_active
    assert EvaluatedVersionReader(None, V2).active("matcher") is None
    ctx = Context(task={"task_id": "t"}, pool_ids=set(), guard=ActionGuard("value"))
    assert active_weights(reader, ctx, "value", "value-v1", value.WEIGHTS) == ("value-v2", V2["weights"])


def test_version_reader_uses_the_file_only_when_the_setting_names_one(tmp_path, monkeypatch):
    database = {"agent_versions": None}
    monkeypatch.delenv("AI_EVALUATE_VERSION", raising=False)
    assert type(version_reader(database, "value", value.WEIGHTS)).__name__ == "MongoVersionReader"
    monkeypatch.setenv("AI_EVALUATE_VERSION", write(tmp_path, V2))
    assert isinstance(version_reader(database, "value", value.WEIGHTS), EvaluatedVersionReader)
    assert type(version_reader(database, "matcher", {"price_fit": 1.0})).__name__ == "MongoVersionReader"


def entry(request_id, version, recommended="P-0001"):
    return {"request_id": request_id, "task_id": f"task-{request_id}", "latency_ms": 100.0,
            "final": {"recommended_property_id": recommended, "outcome": "CONSENSUS"},
            "opinions": {"value": {"agent_version": version}}}


def test_agent_version_must_be_the_same_in_every_debate_of_a_run():
    assert version_compare.agent_version({"R-1": entry("R-1", "value-v2"), "R-2": {"error": "x"}}, "value") == "value-v2"
    with pytest.raises(SystemExit, match="one value version"):
        version_compare.agent_version({"R-1": entry("R-1", "value-v1"), "R-2": entry("R-2", "value-v2")}, "value")


def test_objections_count_debates_and_name_those_where_the_factor_decided_the_leader():
    rows = [{"event_type": "debate.round.2.response", "payload": {"agent": "matcher"}},
            {"event_type": "debate.round.2.response", "payload": {"agent": "auditor", "factors_considered": {
                "findings": [{"rule": version_compare.UNREQUESTED, "verdict": "unfair",
                              "evidence": {"factor": "amenity_extras"}},
                             {"rule": "near_tied_safer_alternative_is_not_ignored", "verdict": "unfair"}]}}}]
    findings = {"R-1": version_compare.auditor_findings(rows), "R-2": [], "R-3": [
        {"rule": version_compare.UNREQUESTED, "verdict": "unfair", "evidence": {"factor": "rating_fit"}}]}
    result = version_compare.objections(findings, "amenity_extras")
    assert result["debates_with_unrequested_factor_objection"] == 2
    assert result["debates_where_amenity_extras_decided_the_leader"] == ["R-1"]
    assert result["auditor_verdicts"] == {"unfair": 3}
    assert version_compare.auditor_findings([]) == []


def write_run(folder, label, entries):
    folder.mkdir()
    (folder / "run-log.json").write_text(json.dumps({"label": label, "entries": entries}))
    for config in CONFIGS:
        (folder / f"{config}.json").write_text(json.dumps({"rankings": {e["request_id"]: [e["final"][
            "recommended_property_id"]] for e in entries}}))


def test_report_compares_two_versions_and_refuses_two_runs_of_the_same_version(tmp_path, monkeypatch):
    monkeypatch.setattr(version_compare, "stored_findings", lambda database, run: {r: [] for r in run["entries"]})
    write_run(tmp_path / "v1", "before", [entry("R-001", "value-v1", "P-0001")])
    write_run(tmp_path / "v2", "after", [entry("R-001", "value-v2", "P-0006")])
    result = version_compare.report(None, tmp_path / "v1", tmp_path / "v2", "value", "amenity_extras")
    assert (result["before"]["agent_version"], result["after"]["agent_version"]) == ("value-v1", "value-v2")
    assert result["difference"]["recommendation_changed"] == ["R-001"]
    assert result["before"]["approval_check"] == {"passed": 1, "of": 1}
    with pytest.raises(SystemExit, match="nothing to compare"):
        version_compare.report(None, tmp_path / "v1", tmp_path / "v1", "value", "amenity_extras")
