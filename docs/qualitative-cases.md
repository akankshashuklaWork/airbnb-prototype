# Qualitative cases (brief 7.3.3)

The brief asks for three cases where the system was wrong, three where the fairness auditor changed the outcome, and one deadlock that forced resolution. This document has the deadlock and the first auditor case, both from real debates on the local stack. The other five need the 50-request benchmark runs (tasks B3, C1 and D1) and are listed at the end with what is missing.

Every case names its `task_id` and `trace_id`. The full stored messages are in `docs/evidence/S16/b5/`. Property ids are shortened to their last six characters where a table would otherwise be unreadable; the JSON files have the full ids.

## How "the auditor changed the outcome" is measured

`python -m app.harness.case_check auditor TASK_ID` replays the stored debate through the chair's decision code twice: once with every stored message, and once with the auditor's challenge, response and vote removed, so the auditor counts as not taking part rather than as a missing agent. The replay with every message must match the stored final result. The auditor changed the outcome when the two replays recommend different properties.

`python -m app.harness.case_check scan` does this for every stored debate. On 2026-11-30 it checked 97 debates on the local stack and skipped 6: 3 stored before `decision_inputs` existed and 3 whose task record is not in the database: the auditor changed the recommendation in one of them, case 4 below (`auditor-scan.json`).

The reason it is rare: the matcher and the risk agent vote with the same rule (keep the leader unless its safety is below 0.5 and the alternative is close), so they usually cast the same vote, and the value agent usually abstains on new listings: with no rating and no reviews its scores, and so its confidence, stay below 0.4. One auditor vote can only change a decision when the other votes are split or there is only one.

## Case 4: the auditor's objection broke a one-vote majority

`task-3c1802c0-031c-4091-84d4-6c988ea4c787`, `trace-42006f64-dcf7-4d65-879a-21248dd4543a`, evidence `auditor-case-1.json`.

Request: 2 guests, under $170 per night, with wifi. This run was part of the US-39 fault check, with `invalid:matcher`: the matcher's opinion was rejected by the harness, so only the risk and value agents gave opinions.

| Listing | Price | Amenities | Consolidated score | Risk score (flags) |
|---|---|---|---|---|
| 1b1147 | 120 | kitchen, wifi | 0.475 | 0.8 (unresponsive host) |
| 5c67dc | 110 | parking, wifi | 0.475 | 0.8 (host cancellations) |
| 528074 | 160 | kitchen, pool, wifi | 0.45 | 0.6 (cancellations, cleanliness) |
| c84a9b | 95 | wifi | 0.4 | 0.8 (host cancellations) |

Votes: risk KEEP 1b1147, value ABSTAIN, auditor SWITCH c84a9b.

The auditor's objection (message 12, `unrequested_factor_changes_recommendation`): the leader 1b1147 led partly because the value agent rewarded its kitchen, which the guest did not ask for; without that factor c84a9b would draw level (counterfactual score gap 0.0).

| | Recommendation | Rule |
|---|---|---|
| With the auditor (stored) | 5c67dc, $110 | 1 KEEP against 1 SWITCH, no majority, so the written rule: shortlist within 0.05 of the top score (1b1147 and 5c67dc), both safety 0.8, lowest price wins |
| Without the auditor (replay) | 1b1147, $120 | the risk agent's KEEP is a majority of 1 of 1 |

Was the objection justified? Partly. The guest asked only for wifi, so a lead built on an unrequested kitchen is a fair thing to question. But the evidence was weak: removing the factor produced a tie, not a clear new leader, and the auditor's own choice c84a9b was not selected. The auditor's vote did not pick the result; it removed a one-vote majority, and the written rule then chose 5c67dc, which has the same safety score as 1b1147, also meets the request, and is $10 cheaper. For this guest that is no worse and slightly better. The weak point is that the result depended on the matcher being missing: with all three agents present, one auditor vote would not have changed it.

## Case 7: deadlock forced by the written rule

`task-b518f529-a1a5-4b2c-98ad-c20b162e3758`, `trace-aebf279a-fc97-4a8d-8c35-b17794104186`, evidence `deadlock-run.json`. Constructed on purpose with `python -m app.harness.case_check deadlock` (fault injection on).

Request: 2 guests, under $150 per night, with wifi and kitchen, sent with `inject_fault: delay:risk:30`, so the risk agent answered too late and its opinion was dropped. Listings created for the case: `twin-a` and `twin-b` (both $100, wifi and kitchen) and `pricier` ($140, wifi).

| Message | What happened |
|---|---|
| 3, 4 | Opinions from the matcher (twin-a 0.75, twin-b 0.75, pricier 0.55) and the value agent (all 0.0). No risk opinion. |
| 5 to 7 | The chair challenged the matcher, the value agent and the auditor. Consolidated: twin-a 0.375, twin-b 0.375, pricier 0.275. |
| 9, 11, 13 | All three abstained: the matcher and the value agent because there was no safety score for the leader, the auditor because the safety evidence was missing. |
| 14 | Final result. |

With no votes there is no majority, so the chair applied the written rule without safety: shortlist within 0.05 of the top score (twin-a and twin-b), then lowest price. They tie on price, so the rule fell back to the smallest property id and selected twin-a, with twin-b as runner-up. Stored `decision_rule_applied`: "The risk agent did not respond and the written rule tied on price without a safety check, so the lexicographically smallest property id was selected." Confidence 0.1875. Limitations shown to the guest: no response from risk, safety not assessed, partial result.

Dissent note stored in the final result (`dissent`, vote tally KEEP 0, SWITCH 0, ABSTAIN 3):

| Agent | Vote | Reason |
|---|---|---|
| auditor | ABSTAIN | Abstained because the available fairness or safety evidence is inconclusive. |
| matcher | ABSTAIN | Abstained because confidence or stored decision evidence is insufficient. |
| value | ABSTAIN | Abstained because confidence or stored decision evidence is insufficient. |

Did the rule give the right answer? Yes, as far as the evidence goes: the two listings are identical in price, amenities and every score, so neither choice is better, and the rule makes the arbitrary step visible instead of hiding it. Two weaknesses: the id tie-break is arbitrary, so the guest should be told that twin-b is just as good (the runner-up field does this); and the stored `outcome` is `PARTIAL`, not `DEADLOCK_FORCED`, because a missing agent overrides the outcome label. The deadlock is only visible in `decision_rule_applied`, so a dashboard that counts outcomes will not count this deadlock.

## Still to do

| Case | Needs |
|---|---|
| 1 to 3: the system was wrong | The adjudicated labels (C1, D1) and the benchmark runs (B3). Pick three requests where the recommendation is not in the human top 10, trace each through its stored rounds and name the flawed message. |
| 5, 6: two more auditor cases | More debates where the votes are split. The benchmark runs (50 requests on the 200-property pool, with ratings and reviews) give the value agent real data, so split votes are more likely; run `case_check scan` after B3. If the runs still produce fewer than three, construct them like case 7 and say so. |
