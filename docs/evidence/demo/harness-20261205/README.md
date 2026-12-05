# Demo rehearsal: brief 7.5.5 harness pieces (2026-12-05)

Gap-analysis to-do #3, harness part. Adds to the section 11 run sheet (`docs/evidence/demo/rehearsal-20261205/`): one
request through the harness with its plan and trace, an invalid agent response rejected, a delayed agent timed out, a
versioned change with its before and after, and the actions an agent may never take. Still open under #3 and not
covered here: the live consumer kill and restart and the live double-booking case (reliability, P3).

## Setup

- `main` at 8891cc0 plus this branch, local stack (`make up`, `make topics`), frontend `npm run dev` on localhost:5173.
- Services started with fault injection and a reviewer token (both dev only, never on a shared server):
  `AI_FAULT_INJECTION=1 AI_REVIEWER_TOKEN=<any local secret> make services-up`
- Ollama running `qwen3:8b`; the parser still falls back to its rules when the model misses the deadline.
- Commands run from `services/ai-service` with `PYTHONPATH` set to the three `shared/*/src` folders.

## Run sheet

Times are UTC.

| # | Step (brief 7.5.5) | What to do | What the audience sees | Time | Trace / ID |
|---|---|---|---|---|---|
| 1 | One request through the harness: plan, trace_id, agent status, result | `python -m app.harness.fault_check` (or ask on `/assistant`), open the baseline task | "How the assistant planned this": trace ID, plan ID and 7 steps with status; six agents "Completed"; "The agents agreed" | 21:34:49 to 21:35:33 (43.6 s: the first request after the laptop woke from sleep) | `trace-8b369788-3680-404b-9c6f-72ec4f81b1c7` |
| 2 | Invalid agent response rejected | Same command, scenario `invalid:matcher`; open the task, then `/ops/trace/<trace>` | Task page: Matcher "Timed out", "A partial result: an agent was missing", "Did not answer in time: matcher". Trace explorer: `agent-matcher INVALID_OUTPUT TASK_MISMATCH` | 21:35:34, verdict after 24.6 s | `trace-9b3b4e83-fd62-4609-90d5-5d887d7d0098` |
| 3 | Delayed agent timed out, debate continues | Scenario `delay:risk:30` (risk answers 30 s late); open the task, then the trace | Risk checker "Timed out", partial result with the limitation naming risk. Trace explorer: `agent-risk LATE_DROPPED took longer than 15s` | 21:36:00, verdict after 23.9 s (limit 60 s) | `trace-908a8243-1628-4d47-9084-1a7b3f359f5d` |
| 4 | Versioned change, before and after | `python -m app.harness.version_check --agent value` | value-v1 ranks cheap 0.66, roomy 0.59; promote value-v2: roomy 0.88, cheap 0.18 (the value agent's order flips); rollback: back to the v1 scores exactly. The final pick stays roomy: one agent changed its vote, the others did not | 21:44:16 | `version-check-value-20261205T214416Z.json` |
| 4b | Benchmark before and after for the same kind of change | Show `docs/evidence/S16/b4/README.md` | value-v1 vs value-v2 on the 50 benchmark requests: auditor objections to an unrequested factor 12 to 9, 3 of 50 recommendations changed (all to a cheaper place), not promoted | saved run, 2026-11-30 | `docs/evidence/S16/b4/comparison-50.json` |
| 5 | Actions prohibited without human approval | Show `services/ai-service/app/harness/guard.py`, run the guard tests | `confirm_booking`, `change_availability`, `send_message` are forbidden for every agent; each agent has an allow-list. 21 tests: 7 agents x 3 forbidden actions, each refused and logged. A booking from an AI result also needs the guest's approval row (`docs/evidence/S16/ai-approval-guard/`) | 21:37:12 | `action-guard-tests-20261205T213712Z.txt` |

## Things to know before the live demo

- Start the services with `AI_FAULT_INJECTION=1` and `AI_REVIEWER_TOKEN`, or step 2 to 4 answer 422 / 401.
- An invalid response shows as "Timed out" on the task page because the harness drops it and the agent never sends a
  valid one before the deadline. The reason (`INVALID_OUTPUT`, `TASK_MISMATCH`) is in the trace explorer, so show both.
- Step 4 changes the value agent only. Since #165 every candidate meets the budget and every required amenity, so a
  matcher weight change moves its scores (0.75 to 0.9) but cannot reorder them; the matcher check now says so
  (`version-check-matcher-20261205T214448Z.json`, `top_choice_note`).
- If the laptop sleeps, Kafka consumers time out and the next debate is slow; keep it awake (`caffeinate -d`).

## Fix made for this rehearsal

`app/harness/version_check.py` (B1) gave its "cheap" listing no amenities while the request asks for wifi and kitchen.
Since #165 the pool drops such a listing, so only one place was ranked and promote could never change the top choice:
both live runs failed (`version-check-before-fix/`). Both listings now carry the requested amenities; the value check
requires the top choice to flip, the matcher check requires the scores to change and the top choice to stay, with the
reason recorded. Tests: `version-check-tests-*.txt`.

## Files

`fault-check-*.json` (3 of 3 scenarios passed), `capture-fault-tasks.mjs` and `fault-task-pages-*.txt` (what each task
page and trace explorer showed), `*-task-page.png`, `*-trace-explorer.png`, `version-check-value-*.json`,
`version-check-matcher-*.json`, `action-guard-tests-*.txt`.
