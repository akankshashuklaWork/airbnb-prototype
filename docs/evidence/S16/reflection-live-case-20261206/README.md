# Reflection catches a wrong-type listing in a live debate (brief 7.5.3)

Checked on 2026-12-06 on one laptop: the full stack from `main` (6e10faa) against the isolated benchmark databases, Ollama not running (rules parser). Gap analysis item 11: "show at least one real case where a check finds a problem". Complements the unit test in `services/ai-service/tests/test_reflection.py` (#212).

## The case

`setup.py` creates, through the real property API, one HOUSE ($180) and two cheaper non-house listings (a CONDO at $90, an APARTMENT at $95), all with wifi and a kitchen, in a city of their own. `probe.py` sends one request to the AI service:

> A house in Reflectville IICDJ for 2 guests from Mar 5, 2027 to Mar 7, 2027, under $300 per night with wifi and a kitchen

The parser reads `property_types: ["HOUSE"]`. Property search does not send the property type, so the candidate pool holds all three listings (`pool: APARTMENT 1, CONDO 1, HOUSE 1`).

## What reflection did

| | Reflection on (`live-reflection-on.json`) | Reflection off, `AI_REFLECTION=off` (`live-reflection-off.json`) |
|---|---|---|
| Risk agent's ranking | HOUSE only | HOUSE, APARTMENT, CONDO |
| Risk agent's reflection | cycles 1, action **REVISE**: first-pass constraint check failed ("These ranked properties break a hard requirement: property-763abd2f…, property-83d80b78…"), both non-house listings dropped, all five checks passed on the revision | cycles 0 (not run) |
| Matcher and value agent | rank the house only (they already apply the type); matcher reflection KEEP (all five pass) | same rankings |
| Final result | CONSENSUS, recommends the HOUSE, **no runner-up** | CONSENSUS, recommends the HOUSE, **runner-up is the CONDO** (wrong type) |
| Trace | `trace-7390ab9b-539a-4dbb-a830-06f4102ad4bd`, task `task-af2cdb36-0d73-444b-a98d-2851dae7be2d` | `trace-c27cdd86-1065-465e-8db3-78b3f2309874`, task `task-142b9750-f3b3-4005-a3dc-f07fbf1cc47a` |

The first-pass check results and the revision record are in the risk agent's round 0 opinion (message 5 of each task), under `reflection`, and the trace can be opened in `/ops/trace/<trace id>`.

## What this shows and does not show

- Reflection found a real problem on the live stack, revised once and stored the revision: without it the risk agent ranked two listings of the wrong type and the chair offered the condo as the runner-up to a guest who asked for a house.
- It did **not** change the recommendation: the house won either way. The effect is on the runner-up and on what the risk agent publishes.
- The case is constructed (three listings made for it). It is realistic because property search ignores the property type, but it is one request, not a measured effect over the benchmark (that is `docs/evidence/S16/benchmark-final/`: no change in 50 requests).
- Not checked in a browser. Cause found and left as it is: property search does not filter by type, so wrong-type listings reach the pool and the agents; reflection is what removes them from the risk agent.
