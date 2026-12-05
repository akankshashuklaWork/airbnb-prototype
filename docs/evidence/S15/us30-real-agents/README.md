# US-30 debate UI on the real agents (gap analysis #12, brief 7.4), 2026-12-05

The earlier US-30 browser checks (`../us30-part*-browser-*.txt`) used a stand-in publisher (`debate4.py`). This run uses
the real agent processes (parser, matcher, value, risk, auditor, chair, explainer from `make services-up`) and a real
`POST /ai/requests` from the page. Script: `../us30-real-agents-check.mjs` (headless Chrome via `playwright-core`).

Run (stack up, `npm run dev` on :5173): `node docs/evidence/S15/us30-real-agents-check.mjs <output folder>`

| Folder | Request | Result |
|---|---|---|
| `./` (first run) | "Two nights in San Jose for two, under $250, parking and a kitchen, rating 4.5+" (no calendar dates) | Debate runs, but the chair's availability re-check has no dates: "No place to recommend", so no approve buttons. Raw property IDs in every round |
| `dated-request/` | "A stay in San Jose for 2 guests from Jan 12, 2027 to Jan 14, 2027, ..." | Recommendation, approve works; raw property IDs in every round (desktop and phone) |
| `after-names-fix/` | same dated request, after the listing-names fix | All checks pass at 1280 and 390 px. The first log in this folder (`...210431Z`) failed only because the phone check ran before the names had loaded; the check now waits up to 5 s for them |

What the guest sees (desktop, `after-names-fix`): agents complete about 9 s after asking (the parser waits for the model);
3 first opinions, 4 challenges (the fairness auditor always gets one), 4 answers and 4 votes; the verdict with
approve / edit / reject; after approve, "View and book this place" links to the place with the dates and guests filled in.
A page refresh rebuilds the whole debate.

Kept as is on purpose: "Source:" lines under Measured evidence cite the raw record (`pool:<pool>/property-...`).

Noted, not fixed here (agent side, P4): the page shows "AI parsing was unavailable; deterministic rules were used" even
with Ollama running `qwen3:8b`, because the parser gives up at its deadline.
