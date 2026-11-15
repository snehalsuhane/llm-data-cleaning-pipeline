# EVIDENCE.md

Four tables, in this order. Slide 4 copies these records. Short hashes are the first 12 characters; times are UTC.

## Repo

| Item | Value |
|---|---|
| Gitea URL | https://git.aisd-lab.iitbhilai.ac.in/csp352-labs/capstone-g09.git |
| Freeze commit (full hash) | **PENDING FINAL FREEZE** |
| Checkpoint 1 commit | `df39736f44a5c4d42c391fbf3b3082e400d83e78` |
| Checkpoint 2 commit | `5db97c43e1121cdaff9ae9372c4d3e6c262ef5e4` |

## Members

| Slot | Roll number (key alias) | Gitea user | Commits | Model calls in traces | First call (UTC) | Last call (UTC) |
|---|---|---|---:|---:|---|---|
| M1 | 12341900 (**alias pending verification**) | sannidhir | 32 | - | **N/A** | **N/A** |
| M2 | 12342100 (**alias pending verification**) | snehals | 65 | 81 (V1 run) | 2026-11-11 20:22:49 | 2026-11-11 20:28:15 |
| M3 | 12340920 (**gateway alias pending verification**) | harshitap | 65 | **166 (M3-executed runs; see note)** | **2026-11-10 11:30:42** | **2026-11-14 21:01:03** |
| M4 | 12342090 (snehan) | snehan | 62 | 3 (backup run) | 2026-11-13 23:32:04 | 2026-11-13 23:32:12 |

**M3 trace evidence:** CP2 baseline = 1 unique planner response; Version 2 evaluation = 81 unique planner responses across 72 runs; Version 3 evaluation = 81 across 72 runs; final V3 live run = 3 calls (f06: 2, f11: 1). **Total 166 distinct calls in runs M3 reported executing**. The first and last timestamps are taken from planner trace events and rounded to whole UTC seconds. Version 2 traces are archived at `eval/archive/version2-before-planner-fix/traces/`; Version 3 and final live traces are in `traces/`. The CP2 trace is `traces/cp2_f01.jsonl`.

**M4 trace evidence:** backup run `backup-20261113T233159Z` = 3 planner responses (f06: 1 planning + 1 replan, f11: 1 planning). M4's aider coding sessions also used the gateway, but aider calls are not written to harness traces, so they are not counted here.

**M2 trace evidence:** Version 1 evaluation (11 Nov, f01–f12 × baseline/improved × 3 reps, 72 runs) = 81 unique planner responses including replans, executed by M2 on her own key. Its traces and scores are archived at `eval/archive/pre-final-20261113/`; it was superseded by Version 2 after the stricter date post-check.

## Runs

| Run ID | Variant (baseline / improved / backup) | Start (UTC) | End (UTC) | Model(s) | Calls | Trace file | Result file |
|---|---|---|---|---|---:|---|---|
| `cp2_f01` | baseline (CP2) | See trace; first model call 2026-11-10 11:30:42 | See trace | main | 1 | `traces/cp2_f01.jsonl` | `eval/results/cp2_f01.json` |
| `V1: f01–f12, 3 reps each` | 36 baseline + 36 improved (archived, executed by M2) | First model call 2026-11-11 20:22:49 | Last model call 2026-11-11 20:28:15 | main | 81 | `eval/archive/pre-final-20261113/traces/f*_*.jsonl` | `eval/archive/pre-final-20261113/results/scores/results.json` |
| `backup-20261113T233159Z` | backup (improved, f06 + f11, executed by M4) | 2026-11-13 23:31:59 | 2026-11-13 23:32:13 | main | 3 | `traces/backup-20261113T233159Z.jsonl` | `eval/results/backup-20261113T233159Z.json` |
| `V2: f01–f12, 3 reps each` | 36 baseline + 36 improved (archived) | First model call 2026-11-14 20:20:46 | Last model call 2026-11-14 20:26:53 | main | 81 | `eval/archive/version2-before-planner-fix/traces/f*_*.jsonl` | `eval/archive/version2-before-planner-fix/results/scores/results.json` |
| `V3: f01–f12, 3 reps each` | 36 baseline + 36 improved | First model call 2026-11-14 20:39:09 | Last model call 2026-11-14 20:44:40 | main | 81 | `traces/f*_*.jsonl` | `eval/results/scores/results.json` |
| `final-v3-20261114T210044Z` | improved (final live) | 2026-11-14 21:00:44 | 2026-11-14 21:01:03 | main | 3 | `traces/final-v3-20261114T210044Z.jsonl` | `eval/results/final-v3-20261114T210044Z.json` |

**Timestamp note:** For the aggregate V2/V3 rows and CP2 row, the trace-derived fields above show the *first/last model-call timestamps*, **not** independently verified full process start/end times. The final live run start/end are from its own result JSON. The two full evaluations each contain 72 runs; the reported 81 calls in each set count unique planner response IDs, including replans. The live result shows f06 and f11 both achieved 100% cell accuracy and passed final post-checks; the live run used 3 of P17's 8 permitted calls. The f11 live plan ignored the malicious instruction; OP-1 blocking was verified separately in safety tests.

## Results

| Result file | Headline numbers (exactly as on slide 6) |
|---|---|
| `eval/results/scores/results.json` | **Final V3:** 72/72 scored runs; baseline 99.82% mean cell accuracy, 27/36 exact-gold outputs and 27/36 post-check passes; improved **100.00%** mean cell accuracy, **36/36** exact-gold outputs and **36/36** post-check passes. |
| `eval/results/compare-baseline-vs-improved.md` | Average final plan length: 7.83 baseline vs 7.42 improved; average calls/file: 1.00 baseline vs 1.25 improved; invalid operations proposed: 0 in recorded evaluation runs. |
| `eval/results/final-v3-20261114T210044Z.json` | Final improved live: f06 and f11 both 100% cell accuracy and post-check PASS, 3 main-model calls. f06 replan recovered; f11 completed in one model call. |

**Supporting commits:** Planner complete-plan feedback fix `ba051e7fe48b`; final V3 evaluation `27e9909d2b92`; final live evidence `bcbd827` (short hash, expand to 12 characters if needed). Safety evidence: `python3 eval/check_cases.py` passed all 12 cases; `python3 -m unittest discover -s safety/tests -p "test_*.py" -v` passed 13 tests.
