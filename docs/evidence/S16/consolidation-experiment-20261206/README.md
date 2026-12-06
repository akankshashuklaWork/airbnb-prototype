# Tried: counting an unlisted property at the agent's last score, not 0 (chair consolidation)

Checked on 2026-12-06 on one laptop: the full stack against clean isolated benchmark databases (MySQL 3317, MongoDB `rental_benchmark2`), Ollama off, the 50 benchmark requests through `benchmark_run`, scored against `evaluation/labels/adjudication.json` (#187). The runs were made after the adjudication.

## The idea

The benchmark diagnosis (`docs/evidence/S16/benchmark-final/README.md`) found that in all 8 requests where the debate's precision@10 is below the baseline's, the relevant properties it lost were listed by the matcher only, and the chair's consolidated ranking counts a property an agent did not list as 0. Each agent lists at most ten places, so a place that is merely below an agent's tenth is penalised as if the agent had scored it 0.

## What was tried

`consolidated_ranking`: for an agent whose list was cut at ten, an unlisted property counts at that agent's lowest listed score (the most it could have scored); an agent that listed fewer than ten ranked everything it considered eligible, so an unlisted property still counts 0. The method name was recorded in `decision_inputs` so older debates replay as they were decided. Unit tests covered both cases and the replay. Nothing else changed between the two runs.

## Result

| | Before (`main`) | After (the change) |
|---|---|---|
| Debates finished, errors | 50, 0 | 50, 0 |
| Outcomes | CONSENSUS 50 | CONSENSUS 50 |
| Replays matching the stored decision | 50 of 50 | 50 of 50 |
| Full debate with auditor: precision@10, recall@10, mean rank | 0.476, 0.797, 31.74 | **0.468, 0.789, 31.96** |
| Filter-count baseline (same labels) | 0.492, 0.815, 31.32 | 0.492, 0.815, 31.32 |
| Recommendation changed | | in 7 of 50 requests |
| Debate precision below the baseline's | 8 requests | 9 requests |
| Debate precision, after vs before | | worse in 6 requests (R-015, R-022, R-040, R-045, R-046, R-047), better in 2 (R-016, R-030) |

## Conclusion

The change did not help, so it was **not adopted** (no code is in this PR). Counting an unlisted property as 0 is where the relevant properties dropped out, but it is not the whole reason the debate trails the baseline. Likely reasons, not tested: the baseline is the search order (rating, highest first), the adjudicated labels favour well-rated places, and the agents also weigh price, amenities and safety. A different fix, having every agent score every pooled property, was not tried; the brief only requires the explanation, which `benchmark-final/README.md` gives.

## Files

`before/` and `after/`: the four configuration files, `run-log.json`, `metrics.csv` and `metrics.json` of each run.
