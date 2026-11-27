"""Score the parser on the 20 golden requests with the REAL local model (REQ-AI-02: at least 18 of 20 with the LLM).

Needs Ollama running with the model pulled (`ollama serve`; `ollama pull qwen3:8b`). Not run by pytest or CI.
From the repo root:

    SRC=shared/event-contracts/src:shared/platform/src:shared/api-contract/src
    PYTHONPATH=${SRC}:services/ai-service:services/ai-service/tests \\
      .venv/bin/python services/ai-service/tests/golden_eval.py --timeout 8

For every request it prints which path answered (`llm`, or `rules` when the model failed or timed out and the parser
fell back), how long it took, and which fields were wrong. Raw output is kept as evidence under docs/evidence/S13/.
"""

from __future__ import annotations

import argparse
import time

from app.agents.requirements import OllamaParser, parse_request
from app.config import load_settings
from golden_scoring import differences, load_golden


def main() -> int:
    args = argparse.ArgumentParser()
    args.add_argument("--timeout", type=float, default=load_settings().parser_timeout_s, help="seconds per model call")
    options = args.parse_args()
    settings = load_settings()
    llm = OllamaParser(settings.ollama_url, settings.ollama_model, timeout=options.timeout)
    print(f"model={settings.ollama_model} timeout={options.timeout}s started={time.strftime('%Y-%m-%dT%H:%M:%S%z')}")
    correct = fell_back = 0
    for case in load_golden():
        began = time.monotonic()
        parsed = parse_request(case["request"], llm)
        seconds = time.monotonic() - began
        wrong = differences(case["expected"], parsed.requirements.model_dump(mode="json"))
        if case["expects_warning"] and not parsed.warnings:
            wrong["warnings"] = ("at least one", [])
        method = parsed.parser["method"]
        fell_back += method != "llm"
        correct += not wrong
        print(f"{case['id']} {method:5} {seconds:6.1f}s {'OK ' if not wrong else 'BAD'} {case['request'][:70]}")
        if wrong:
            print(f"      wrong: {wrong}")
    print(f"RESULT: {correct}/20 correct; {fell_back}/20 answered by the rules fallback instead of the model")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
