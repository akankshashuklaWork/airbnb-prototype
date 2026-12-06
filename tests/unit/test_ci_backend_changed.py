"""scripts/ci_backend_changed.py: which pull requests may skip the backend CI jobs."""
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "ci_backend_changed.py"
spec = importlib.util.spec_from_file_location("ci_backend_changed", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


@pytest.mark.parametrize("paths", [
    ["frontend/src/ops/AiDashboard.tsx"],
    ["frontend/src/App.tsx", "frontend/package-lock.json", "docs/ui-pages/ai-dashboard.md"],
    ["docs/evidence/S12/ai-dashboard/ai-dashboard-guest-375.png", "docs/project-progress.md", "docs/requirements-traceability.md", "docs/ui-spec.md"],
])
def test_ui_only_changes_skip_the_backend_jobs(paths):
    assert module.needs_backend(paths) is False


@pytest.mark.parametrize("paths", [
    ["services/ai-service/app/main.py"],
    ["frontend/src/App.tsx", "shared/event-contracts/payloads.yaml"],                     # one backend file is enough
    ["docs/api-specification.md"], ["docs/database-design.md"], ["docs/kafka-event-contracts.md"],   # read by the unit tests
    ["docs/architecture.md"],                                                                 # not on the allowlist: runs
    [".github/workflows/ci.yml"], ["scripts/ci_backend_changed.py"], ["docker-compose.yml"], ["Makefile"], ["README.md"],
    ["frontend-tools/build.py"],                                                              # a prefix must end at a folder
    ["docs/evidence-notes.md"],
    ["docs/evidence/S15/d9-approval-study-20261205/scripts/d9b_check.py"],                    # Python anywhere runs the checks
    ["frontend/tools/gen.py"],
    [], [""], ["   "],                                                                        # nothing to look at: run everything
])
def test_everything_else_runs_the_backend_jobs(paths):
    assert module.needs_backend(paths) is True


def test_script_prints_the_value_the_workflow_reads():
    def run(text):
        return subprocess.run([sys.executable, str(SCRIPT)], input=text, capture_output=True, text=True, check=True).stdout.strip()

    assert run("frontend/src/App.tsx\ndocs/ui-pages/x.md\n") == "backend=false"
    assert run("frontend/src/App.tsx\nservices/a.py\n") == "backend=true"
    assert run("") == "backend=true"
