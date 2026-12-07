# Qualitative cases on the AWS EKS deployment, 2026-12-07 (brief 7.3.3)

The cases in `docs/qualitative-cases.md` re-run on the deployed system on AWS EKS, in the isolated namespace
`airbnb-bench` described in `../benchmark-eks-20261207/README.md` (rules parser, `AI_FAULT_INJECTION=1`). Commands from
`services/ai-service` in the runner pod, with `--user-url http://user-service:8001 --property-url http://property-service:8002 --ai-url http://ai-service:8007` where they take them.

| Case | Command | Result on EKS | Same as the write-up? |
|---|---|---|---|
| 1 to 3, the system was wrong | scored from the `main` run of the EKS benchmark; `python -m app.harness.case_check auditor TASK` per case (`case-R-0xx.json`), stored messages exported from MongoDB (`messages-TASK.json`, 19 messages each) | wrong in R-004, R-009, R-014, R-015, R-024, R-034, R-039, R-049. Case 1 R-015: P-0075 recommended (CONSENSUS, 3 of 3). Case 2 R-014 and case 3 R-009 as written up | yes: same 8 requests, same recommendations; new task and trace ids |
| 4, auditor changed a stored debate | `case_check scan` over every debate in this namespace | 153 debates checked, 0 skipped; the auditor changed the recommendation in exactly the 2 constructed cases below and in none of the 150 benchmark debates (`auditor-scan.json` is the scan before cases 5 and 6, `auditor-scan-after-constructed.json` after) | case 4 came from older debates on a laptop database; it has no counterpart here |
| 5, safer rival | `case_check auditor-run safer-rival` | stored RESOLVED_BY_RULE, the safer listing; without the auditor CONSENSUS on the flagged-host listing (2 of 3). Replay matches the stored result | yes |
| 6, no safe shortlist | `case_check auditor-run no-safe-shortlist` | stored NO_MATCH; without the auditor CONSENSUS (2 of 3). Replay matches | yes |
| 7, deadlock | `case_check deadlock` (`inject_fault: delay:risk:30`) | DEADLOCK_FORCED, confidence 0.1875, auditor, matcher and value ABSTAIN, recommendation chosen by the written rule; 15 stored messages | yes, same outcome as `../b5/deadlock-run-after-fix-20261206T122036Z.json` |

Task and trace ids are inside each file. The constructed cases (5, 6, 7) create their own host, city and listings
through the real APIs, so their ids and property ids differ from the laptop run.

Not shown here: whether the write-up's reading of each case is right. This folder shows the same behaviour on the
deployed system; the judgment of each case is in `docs/qualitative-cases.md`.
