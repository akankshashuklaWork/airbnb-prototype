# AI dashboard (AI debates tab) — page brief

Story US-38 (frontend half) · Requirements: REQ-ANL-07, REQ-UI-06 (R-8.4) · Route: `/ops/ai` (ui-spec 1) · Code: `frontend/src/ops/AiDashboard.tsx`, tests `frontend/src/ops/ai-dashboard.test.tsx`, browser check `frontend/e2e/ai-dashboard.e2e.mjs`. Backend (already merged, not changed here): `GET /analytics/ai` in `services/analytics-service`, definitions in `app/domain/ai_stats.py`.

Written before implementation, as the page protocol requires (ui-spec 10).

## 1 Purpose
Show the team and the reviewer how the AI debate behaved over a chosen period: when each agent published, how much the agents disagreed, how many challenges and votes there were, how often the chair recorded a dissent, what guests did with the recommendations, and the latest precision@10 and recall@10. It answers the brief's AI dashboard list (section 8) from numbers the backend aggregates from the stored debate.

## 2 Route and data
* `/ops/ai`, any signed-in account (guest or host). It is the "AI debates" tab of the operations pages (`OpsLayout` in `frontend/src/ops/OpsPages.tsx`, with the Platform and Trace explorer tabs); the account menu links to Operations. The numbers are aggregates; the backend never returns a guest id.
* One request: `GET /analytics/ai?days=` with days 1, 7, 30 or 90 (the backend accepts 1 to 90).
* The shape is in `docs/api-specification.md` (`agent_timeline`, `disagreement_size`, `challenge_count`, `votes`, `dissent_rate`, `precision_at_10`, `recall_at_10`, `approval_categories`). The page adds no field and computes no new metric.

## 3 Project-specific requirements
* **Missing is not zero.** `dissent_rate`, the disagreement averages and precision/recall can be `null`. They show "No debates yet" or "No evaluation run recorded", never `0`. Precision and recall come from the latest stored evaluation run; when none exists the page says so. It does not show a number it was not given.
* **Definitions on the page.** Every metric has a one-line note taken from `ai_stats.py` (for example "median and slowest seconds after the request was created").
* **Charts have a table twin** (the shared chart cards give "Show table"). The agent timeline is a real table.
* **Refresh.** Requests again five seconds after each answer finishes while the tab is visible; hidden tab stops and resumes on return; 4.5 s deadline per request. A failed request shows an error state with the trace id and a retry button; it never keeps old numbers on screen as if they were current.
* **No traffic yet** shows an empty state naming the period, not a wall of zeros.

## 4 Component hierarchy
```
AiDashboard
  OpsLayout (tabs, h1 "AI debates", intro) · period select
  [loading | error + retry | empty | content]
    Metrics (dl): debates challenged, challenges, avg distinct first choices, avg disagreement score, dissent rate, precision@10, recall@10
    Agent timeline (table: agent, message, count, median s, slowest s, bar of median)
    SegmentedBarCard: votes (KEEP / SWITCH / ABSTAIN)
    BarChartCard (horizontal): guest decisions; BarChartCard (horizontal): rejection reasons
```

## 5 Responsive behaviour
One column on a phone. Two chart columns from `lg`. The timeline table scrolls inside its own container, so the page never scrolls sideways.

## 6 Accessibility
One h1, labelled period select, `role="status"` for loading, table with header cells, charts with text alternatives, 44 px controls. axe-core (WCAG 2 A/AA, colour contrast) must be clean at 375, 768 and 1280.

## 7 Not done
The platform dashboard and trace explorer are in the same operations section (PR #129). Precision and recall stay empty until a real evaluation run is stored (there is none yet). The plan is not rendered on the assistant page.
