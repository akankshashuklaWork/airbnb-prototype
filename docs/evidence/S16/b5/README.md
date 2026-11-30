# B5: qualitative cases

Run on 2026-11-30 (UTC) on one laptop with the full local stack started from main with `AI_FAULT_INJECTION=1`. The write-up is `docs/qualitative-cases.md`.

| File | What it is |
|---|---|
| `auditor-scan.json` | `python -m app.harness.case_check scan`: every stored debate replayed with and without the auditor |
| `auditor-case-1.json` | `python -m app.harness.case_check auditor task-3c1802c0-031c-4091-84d4-6c988ea4c787`: case 4, with all stored messages |
| `deadlock-run.json` | `python -m app.harness.case_check deadlock`: case 7, a new debate with `inject_fault: delay:risk:30`, with all stored messages |
| `b5-tests.txt` | 22 tests passed: the new `test_case_check.py` (4, one on a real MongoDB), `test_debate_check.py` and `test_concurrent_debates.py` |
| `b5-ruff.txt` | `ruff check .` over the whole repo |

Done: the deadlock (case 7) and one auditor case (case 4). Not done: the three wrong recommendations and two more auditor cases, which need the labels and the benchmark runs. The full ai-service suite: 504 passed and 1 failed, the same `test_requests_real.py` test that also fails on main while the live stack is running.
