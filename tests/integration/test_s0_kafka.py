"""Real-broker check of the S0 failure contract. Needs the compose stack and topics:

    make up && make topics && RUN_INTEGRATION=1 .venv/bin/python -m pytest tests/integration -q
"""
from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import pytest

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.environ.get("RUN_INTEGRATION") != "1", reason="set RUN_INTEGRATION=1 with the compose stack running"),
]

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "smoke_s0.py"


def test_s0_produce_consume_duplicate_retry_and_dead_letter():
    spec = importlib.util.spec_from_file_location("smoke_s0", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.run_smoke(os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092"))
    failed = [name for name, ok in result["checks"].items() if not ok]
    assert not failed, f"failed checks: {failed}"
