# B5: qualitative cases

Run on 2026-11-30 (UTC) on one laptop with the full local stack started from main with `AI_FAULT_INJECTION=1`. The write-up is `docs/qualitative-cases.md`.

| File | What it is |
|---|---|
| `auditor-scan.json` | `python -m app.harness.case_check scan`: every stored debate replayed with and without the auditor |
| `auditor-case-1.json` | `python -m app.harness.case_check auditor task-3c1802c0-031c-4091-84d4-6c988ea4c787`: case 4, with all stored messages |
| `deadlock-run.json` | `python -m app.harness.case_check deadlock`: case 7, a new debate with `inject_fault: delay:risk:30`, with all stored messages |
| `auditor-run-safer-rival.json` | `python -m app.harness.case_check auditor-run safer-rival`: case 5, a new debate on the stack started from main (no fault injection), with all stored messages and both replays |
| `auditor-run-no-safe-shortlist.json` | `python -m app.harness.case_check auditor-run no-safe-shortlist`: case 6, the same way |
| `b5-tests.txt` | 22 tests passed: the new `test_case_check.py` (4, one on a real MongoDB), `test_debate_check.py` and `test_concurrent_debates.py` |
| `b5-ruff.txt` | `ruff check .` over the whole repo |

Done: the three auditor cases (4, 5 and 6), the deadlock (case 7) and the three wrong recommendations (cases 1 to 3). Cases 1 to 3 come from the benchmark run in `docs/evidence/S16/benchmark-final/` (judged against D1's adjudication, whose labels are not yet two independent human passes), with their stored messages in `b5-cases-1-3.json` there.

Cases 5 and 6 were added later on 2026-11-30 (UTC) on main including #165. `b5-tests.txt` and `b5-ruff.txt` are from that change: the full ai-service suite against a real MongoDB with none skipped, including `test_case_check.py` (9 tests: both constructed setups through the real agents in-process with the four votes and both replays checked, and the helpers). Two deliberate breaks each made a test fail: rating a listing that has no rating, and giving the leader a reliable host.
