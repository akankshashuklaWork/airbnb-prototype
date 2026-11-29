from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SERVICE = ROOT / "services" / "ai-service"

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("RUN_AI_STACK") != "1",
        reason="set RUN_AI_STACK=1 with the compose stack and scripts/run_services.sh running",
    ),
]


def run_check(tmp_path, *args):
    output = tmp_path / "report.json"
    env = {
        **os.environ,
        "PYTHONPATH": os.pathsep.join(
            str(path) for path in (
                SERVICE,
                ROOT / "shared" / "event-contracts" / "src",
                ROOT / "shared" / "platform" / "src",
                ROOT / "shared" / "api-contract" / "src",
            )
        ),
    }
    completed = subprocess.run(
        [sys.executable, "-m", "app.harness.debate_check", *args, "--output", str(output)],
        cwd=SERVICE, env=env, capture_output=True, text=True, timeout=600,
    )
    assert output.exists(), completed.stderr
    return completed.returncode, json.loads(output.read_text(encoding="utf-8"))


def test_three_concurrent_debates_are_isolated_and_replayable(tmp_path):
    code, report = run_check(tmp_path, "run", "--debates", "3", "--rounds", "1", "--contamination")
    round_one = report["rounds"][0]
    assert round_one["states"] == ["AWAITING_APPROVAL"] * 3
    assert round_one["all_debates_overlap_in_time"] is True
    for item in round_one["reports"]:
        assert item["violations"] == []
        assert item["replay"]["matches"] is True
    assert report["contamination"]["detected"] is True
    assert report["contamination"]["violations_before"] == []
    assert report["contamination"]["replay_after"]["matches"] is True
    assert code == 0
