# Why B+S+K+Other is slower: diagnosis runs, 2026-11-30

Two runs of the B+S+K+Other configuration (3 parser consumers, 3 recorder consumers, semantic cache on), same plan as the
four-configuration comparison: JMeter, 100 users, 300 s, 10 s ramp-up, 24 texts (8 distinct, 16 reworded), cache warmed
once. `tests/performance/diag_monitor.py` sampled the stack during each run.

| Run | Debate agents | Finished | Per second | New cache entries in the window |
|---|---|---:|---:|---:|
| `agents-on` | running | 57 | 0.214 | 2 |
| `agents-off` | stopped | 30 | 0.103 | 6 |

The original slide 5 run of this configuration gave 57 finished, 0.202 per second.

## What the monitor and the parser logs show

| Measure | agents-on | agents-off |
|---|---|---|
| Recorder Kafka lag (`ai-recorder`) | 0 in every sample | 0 in every sample that has a value |
| Parser process CPU | about 0 percent | about 0 percent |
| Ollama CPU | about 580 percent on average during the run, up to about 790 | about 740 percent on average, also before the run started |
| MongoDB | about 107 queries per second, container about 42 percent CPU | about 106 queries per second |
| Machine idle CPU during the run | about 17 percent | about 14 percent |
| Messages the parser handled | 86 | 97 |
| Parser time per message, p50 / p90 / max | 0.8 s / 44 s / 143 s | 0.0 s / 61 s / 151 s |
| Messages over 30 s | 16 | 17 |

Parser times come from `latency_ms` in the `PROCESSED` lines of the parser logs, saved per run as `parser_messages.csv`.

## Reading

- The recorders were never behind, so three of them could not help. This configuration was a guess and it was the wrong one.
- MongoDB was busy with polling but not saturated.
- Stopping the debate agents did not help; the agents-off run finished fewer requests.
- Most messages take under a second (cache hits). About 16 to 17 per run take 30 to 151 s. 150 s is the parser timeout these
  runs set, so many of the slow ones waited for the full timeout and then fell back to the rules. A fallback result is not
  stored in the cache, so the same texts can miss again.
- Each parser consumer handles one message at a time and Kafka keeps order within a partition, so a slow message also holds
  the cache hits behind it. With 3 consumers there are 900 consumer-seconds in a 300 s window; 16 messages of about 90 s use
  most of them.

This is a reading of the logs, not a proof. The logs do not separate the model call from the embedding lookup of the cache,
both of which go to the same Ollama server. The new-entry counter (2 and 6) counts only misses the model finished in time.

## Limits

- One run each. The laptop was on battery at least by the end of these runs; the power source during each run was not
  recorded, and battery power can lower CPU speed.
- The parser lag numbers grew during each run (from about 105 to about 150) and never drained; their absolute size is not
  reliable because of how offsets are committed, so only the trend is used.
- A run of B+S+K against the new fast-fallback configuration (BSKF) was attempted the same night. The laptop went to sleep
  during it, so both results were discarded and are not here.

## Next step

Run `--only BSK,BSKF` with the laptop on power and the lid open (BSKF sets the parser timeout to 8 s after the cache is
warmed, so a miss falls back to the rules in at most 8 s), at least twice each.

## Files

Per run: `ai_intake_summary.csv`, `metadata.json`, `monitor.csv` (one row about every 15 s), `parser_messages.csv`
(one row per message the parser finished), and the round trips JMeter recorded (`BSKO_ThreeRecorders_100users-roundtrips.jtl`; a dashboard can be
built from it with `jmeter -g`). The parser and recorder service logs of each run are committed here too (`parser-0..2.log`, `recorder-0..2.log`, JSON lines; force-added because `*.log` is ignored). The full JMeter result files stay on the machine that ran them.
