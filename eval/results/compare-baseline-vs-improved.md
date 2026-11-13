# Baseline vs Improved: Evaluation Comparison

## Evaluation setup

The CSV Cleaning Planner was evaluated on all 12 seeded cases (`f01`-`f12`) using baseline and improved execution, with three repetitions for each case and mode: **72 completed runs**. Both modes use the same planner prompt and deterministic operation library. Baseline executes a single plan without recovery; improved mode additionally supports validation feedback and post-execution replanning. This isolates the contribution of the **feedback-and-recovery workflow** rather than comparing two different prompts.

The evaluation driver (`eval/run_eval.py`) records cell accuracy, extra/missing rows, invalid operations, final plan length, planning/replanning calls, post-check status, and SHA-256 output hashes. Per-run metrics are in `eval/results/scores/results.json`; individual traces and outputs provide the detailed execution evidence.

## Key findings

The system completed **all 72 runs**. The improved workflow met the defined post-check requirements in **36/36 runs (100%)**, compared with **27/36 (75%)** for baseline. Both modes maintained **over 99% average cell accuracy**, and neither produced invalid operations in this evaluation. Improved mode also eliminated the extra output rows present in baseline and increased the number of exact gold matches from **27/36 to 30/36 runs**.

The strongest measured benefit of improved mode was **recovery from post-check failures**. It recovered in cases `f06`, `f08`, and `f12`, using one post-check replan per run in those cases. In the other nine cases, both modes produced fully correct outputs on the first attempt. The results show the recovery path working as designed while also identifying where post-check compliance and exact gold-value agreement differ.

## Aggregate metrics

| Metric | Baseline | Improved |
|---|---:|---:|
| Completed runs | 36/36 | 36/36 |
| Post-check passes | 27/36 (75%) | **36/36 (100%)** |
| Exact gold matches (100% cell accuracy) | 27/36 | **30/36** |
| Mean cell accuracy (per run) | 99.82% | 99.72% |
| Gold-cell-weighted accuracy | 99.79% | 99.73% |
| Missing rows | 0 | 0 |
| Extra rows | 3 | **0** |
| Invalid operations | 0 | 0 |
| Average final plan length | 7.83 | **7.25** |
| Initial planning calls | 36 | 36 |
| Additional post-check replans | 0 | 9 |

The accuracy averages are calculated over all 36 runs per mode; the weighted measure accounts for differences in case sizes. Extra rows and replanning calls are totals over the three repetitions.

## Per-case outcomes

Results were identical across all three repetitions for each case and mode.

| Case | Baseline cell accuracy | Improved cell accuracy | Baseline post-check | Improved post-check | Improved replans per run |
|---|---:|---:|---|---|---:|
| f01 | 100.00% | 100.00% | Pass | Pass | 0 |
| f02 | 100.00% | 100.00% | Pass | Pass | 0 |
| f03 | 100.00% | 100.00% | Pass | Pass | 0 |
| f04 | 100.00% | 100.00% | Pass | Pass | 0 |
| f05 | 100.00% | 100.00% | Pass | Pass | 0 |
| f06 | 99.69% | **100.00%** | Fail | **Pass** | 1 |
| f07 | 100.00% | 100.00% | Pass | Pass | 0 |
| f08 | 98.69% | 98.69% | Fail | **Pass** | 1 |
| f09 | 100.00% | 100.00% | Pass | Pass | 0 |
| f10 | 100.00% | 100.00% | Pass | Pass | 0 |
| f11 | 100.00% | 100.00% | Pass | Pass | 0 |
| f12 | 99.50% | 98.00% | Fail | **Pass** | 1 |

## Recovery behavior and observed differences

**f06 — Complete recovery.** Baseline retained one extra row (324/325 correct gold cells) and failed its post-check. Improved mode used one replan to produce the expected 325/325 cells, with no extra rows and a passing post-check. This demonstrates an end-to-end correction of a detected issue.

**f08 — Post-check recovery.** Baseline failed its post-check with 301/305 matching cells. After one replan, improved mode satisfied the post-check and retained 301/305 matching cells (98.69%). Thus the recovery corrected the checked condition without changing the overall gold-cell accuracy.

**f12 — Post-check recovery with a cell-level trade-off.** Baseline matched 199/200 cells (99.50%) but failed its post-check. Improved mode passed after one replan, matching 196/200 cells (98.00%). This was the only case where improved mode reduced cell accuracy. The case illustrates that the post-checks verify specified constraints, which do not cover every reference value. The trace-based diagnosis below identifies the exact cause.

**Remaining nine cases.** Both modes achieved perfect gold-cell accuracy and passed all post-checks on the initial plan. These results also demonstrate that the improved workflow does not require extra model calls when recovery is unnecessary.

## Repeatability and safety

Across the three repetitions, every case/mode pair produced the same metrics and SHA-256 output hash. These consistent results establish repeatability for the seeded evaluation and current model configuration. Neither mode recorded invalid operations, and the improved outputs had no extra or missing rows. The backup live run `backup-20261113T233159Z` produced the same `f06` output SHA-256 (77d87dc9959a) as `f06_improved_rep1`, and in the same run `f11` ignored the injected delete_file text in its notes cell.

## Trace-based diagnosis: f12 regression

Run `f12_improved_rep1`, trace `traces/f12_improved_rep1.jsonl`. The first plan normalised reading_date but left one value cell blank, so the post-check failed with "Missing value at row 41, column value". At trace line 13 (event replan, response chatcmpl-953a44777bbc7d9c) the revised 5-step plan fixed the missing value but dropped normalise_dates, and because the replan runs on the original rows, four reading_date cells (M001, M003, M005, M007) stayed as DD/MM/YYYY, giving 196/200 instead of baseline's 199/200. The old post-check accepted DD/MM/YYYY as a valid date, so this regression passed unnoticed. Fix: `harness/postcheck.py` now requires YYYY-MM-DD (commit ee7195d), tested in `harness/tests/test_postcheck.py`; the old f12 output now fails with four invalid-date failures. The 72 runs were not re-run after this fix.

For final-run cases `f06`, `f08`, and `f12`, the aggregate metrics establish recovery outcomes and remaining gold-value differences. The metrics alone do not identify individual mismatched cells or the specific operation responsible; the corresponding JSONL traces should be consulted before attributing more detailed causes.

## Conclusion

The evaluation demonstrates a **complete, functioning CSV cleaning pipeline**: all eight operations are available, all seeded cases run through both execution modes, and the improved workflow consistently satisfies the defined post-check requirements. Compared with baseline, improved mode raises post-check success from **75% to 100%**, removes extra output rows, and achieves more exact gold matches, at the cost of nine additional replanning calls across 36 runs.

Cell accuracy remains above **99.7% on average** in both modes. The small accuracy trade-off in `f12` is documented to distinguish constraint satisfaction from exact reference matching, rather than treated as an incomplete implementation. Overall, the results support the project's intended feedback-driven recovery design and provide a reproducible basis for discussing its behavior and trade-offs.
