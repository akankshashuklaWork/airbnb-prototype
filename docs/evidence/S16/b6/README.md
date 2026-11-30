# B6: dashboard data for the plan, trace, agent status and final result

Checked on 2026-11-30 (UTC) on one laptop against the full local stack. One request ("... for 2 guests ... under $150 per night with wifi") was sent as a new guest against three new listings in a new city, and the two responses below were saved after the task reached AWAITING_APPROVAL. Ollama was not running, so the parser used its deterministic rules; the response says so in `warnings`.

- `task-response.json`: `GET /ai/tasks/{task_id}`
- `results-response.json`: `GET /ai/results/{task_id}`

Both routes need the guest's bearer token and only answer for the guest who owns the task. The WebSocket stream (`/ai/tasks/{task_id}/stream`) sends each debate message and each state change as it happens, not the task object.

## Where each required item comes from

| Brief 7.5.5 item | Field | Example in this run | Shown in the frontend by |
|---|---|---|---|
| Plan | `GET /ai/tasks/{id}` `plan`: `plan_id`, `status`, `steps[]` (`step_id`, `name`, `agent`, `input_ref`, `expected_output`, `status`), `changes[]` | 7 steps, all `DONE`, plan `COMPLETED`, no changes | `frontend/src/assistant/PlanPanel.tsx` on the task page |
| trace_id | `GET /ai/tasks/{id}` `trace_id` | `trace-509409c2-3307-4818-9c11-f488b36f7be5` | `PlanPanel.tsx`, linked to `/ops/trace/{trace_id}` (`frontend/src/ops/OpsPages.tsx`) |
| Agent status | `GET /ai/tasks/{id}` `agents.{parser,matcher,risk,value,auditor,chair,explainer}`: `status` (WAITING, COMPLETED or TIMED_OUT), and for the three ranking agents `published_at`, `top1`, `confidence`; for the explainer `published_at` and `method` (`template` or `llm`); `missing_agents`; `round`, `challenges_count`, `votes_count` | all six `COMPLETED`, round 2, 4 challenges, 4 votes, no missing agents | `AgentRows` in `frontend/src/assistant/DebateView.tsx` |
| Final result | `GET /ai/results/{id}` `final`: `status`, `outcome`, `recommended_property_id`, `runner_up_property_id`, `confidence`, `vote_tally`, `dissent`, `risks`, `limitations`, `missing_agents`, `decision_rule_applied`, `rationale`, `availability_verified_at`, `plan_id`; `explanation`: `explanation_text`, `evidence_facts`, `generated_by`; `approval` | `CONSENSUS`, `AWAITING_APPROVAL`, explanation `generated_by.method` = `template`, no approval yet | `frontend/src/assistant/RecommendationDecision.tsx` |
| Task state and history | `GET /ai/tasks/{id}` `state`, `state_history[]` (`state`, `at`) | `AWAITING_APPROVAL`, 4 history entries | the task page status line |

`result_available` in the task response turns true once the final result is stored, so a page can wait for it before calling `/ai/results/{id}`. Before that, `/ai/results/{id}` answers 409 `RESULT_NOT_READY`.

## Explainer status

The first check found that the `agents` object had no `explainer` entry, because the recorder did not record a status for the explainer. The recorder now sets `agents.explainer` when it stores `ai.results.explained`: `status` COMPLETED, `published_at`, and `method` from the explanation's `generated_by`. Until then the task view shows it as WAITING. The explainer is not part of `missing_agents`, and the watchdog does not mark it TIMED_OUT, because it runs after the chair's decision and a missing explanation does not change the result.

Checked on 2026-11-30 (UTC) on the full local stack with the same kind of request, `task-94679d42-4302-492e-a443-b55f3443237a`, `trace-3a5a0148-9655-4eb6-ace8-b5e0d18c38c2`:

- `explainer-task-before.json`: `GET /ai/tasks/{id}` right after the request was accepted, explainer `WAITING`.
- `explainer-task-after.json`: the same route after the explanation was published, all seven agents `COMPLETED`, explainer `method` `template` (Ollama was not running).
- `explainer-results.json`: `GET /ai/results/{id}`, whose `explanation.generated_by.method` matches.

`frontend/src/assistant/DebateView.tsx` lists its own six agents, so the new entry does not change the page; showing it is a one-line addition to that list on the frontend side (C6).
