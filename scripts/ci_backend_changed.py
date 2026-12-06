"""Decide whether a pull request needs the backend CI jobs (lint + unit tests, Integration).

    git diff --name-only HEAD^1 HEAD | python scripts/ci_backend_changed.py      # prints backend=true or backend=false

A pull request is UI-only when EVERY changed file is on the allowlist below: the frontend, the page briefs, the evidence
folder and the three progress and planning documents the backend tests do not read. Anything else runs the backend jobs:
Python (any .py file, wherever it is, the evidence folder included),
shared contracts, the contract documents the unit tests read (docs/api-specification.md, docs/database-design.md,
docs/kafka-event-contracts.md), scripts, compose files, the workflow itself, and this file. An empty list also runs them,
so a failed diff can never skip a check by accident.
"""
from __future__ import annotations

import sys

UI_ONLY_PREFIXES = ("frontend/", "docs/ui-pages/", "docs/evidence/")
UI_ONLY_FILES = frozenset({"docs/ui-spec.md", "docs/project-progress.md", "docs/requirements-traceability.md"})


def needs_backend(paths: list[str]) -> bool:
    changed = [p.strip() for p in paths if p.strip()]
    if not changed:
        return True
    return any(p.endswith(".py") or not (p.startswith(UI_ONLY_PREFIXES) or p in UI_ONLY_FILES) for p in changed)


if __name__ == "__main__":
    print(f"backend={'true' if needs_backend(sys.stdin.read().splitlines()) else 'false'}")
