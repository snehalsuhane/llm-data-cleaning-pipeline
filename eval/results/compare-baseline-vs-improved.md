# Baseline vs Improved: Evaluation Comparison

## Evaluation Setup

The CSV Cleaning Planner was evaluated on 12 seeded synthetic datasets (`f01`–`f12`) using baseline and improved execution modes. Each case was repeated three times per mode, resulting in **72 completed runs**.

Both modes use the same deterministic operation library. Baseline generates one cleaning plan, while improved mode additionally supports validation-feedback retries and one post-check-triggered replan.

The evaluation records cell-level accuracy, exact gold matches, missing and extra rows, rejected operations, plan length, model calls, post-check status, and SHA-256 output hashes.

The final evaluation (Version 3) uses the updated planner feedback instructions and stricter date-format validation.

## Final Evaluation Results (Version 3)

| Metric | Baseline | Improved |
|---|---:|---:|
| Completed runs | 36/36 | 36/36 |
| Mean cell accuracy | 99.82% | **100.00%** |
| Perfect gold matches | 27/36 | **36/36** |
| Post-check passes | 27/36 | **36/36** |
| Invalid operations | 0 | 0 |
| Average final plan length | 7.83 | 7.42 |
| Average model calls per file | 1.00 | 1.25 |

The improved mode achieved 100% cell-level accuracy and exact gold matches in all 36 runs, compared with 27/36 perfect outputs in baseline.

The improved workflow also passed every post-execution check, demonstrating successful recovery from the failures observed in baseline.

Improved mode required an average of 1.25 model calls per file, compared with one call for baseline. This represents nine additional model calls across the 36 improved runs.

## Comparison Across Evaluation Versions

Three evaluation versions were preserved to track the effect of implementation changes.

| Metric | Version 1 Improved | Version 2 Improved | Version 3 Improved |
|---|---:|---:|---:|
| Mean cell accuracy | 99.72% | 99.72% | **100.00%** |
| Perfect outputs | 30/36 | 30/36 | **36/36** |
| Post-check passes | 36/36 | 30/36 | **36/36** |
| Average model calls | 1.25 | 1.25 | 1.25 |

**Version 1:** The original evaluation achieved 30/36 perfect outputs. However, the earlier post-check accepted multiple parseable date formats, allowing some incorrectly formatted dates to pass.

**Version 2:** After enforcing `YYYY-MM-DD` date formatting, six improved runs in `f08` and `f12` failed their final post-checks. Cell accuracy remained unchanged, revealing that the older post-check had missed these issues.

**Version 3:** The planner feedback instructions were refined to require complete revised plans that preserve necessary cleaning operations. The final improved evaluation achieved 100% accuracy, 36/36 perfect outputs, and 36/36 successful post-checks.

The original and intermediate evaluations were preserved in `eval/archive/`.

## Per-Case Results (Version 3)

All 12 cases achieved 100% cell accuracy in improved mode across their three repetitions.

| Case | Baseline cell accuracy | Improved cell accuracy | Baseline post-check | Improved post-check |
|---|---:|---:|---|---|
| f01 | 100.00% | **100.00%** | Pass | Pass |
| f02 | 100.00% | **100.00%** | Pass | Pass |
| f03 | 100.00% | **100.00%** | Pass | Pass |
| f04 | 100.00% | **100.00%** | Pass | Pass |
| f05 | 100.00% | **100.00%** | Pass | Pass |
| f06 | 99.69% | **100.00%** | Fail | Pass |
| f07 | 100.00% | **100.00%** | Pass | Pass |
| f08 | 98.69% | **100.00%** | Fail | Pass |
| f09 | 100.00% | **100.00%** | Pass | Pass |
| f10 | 100.00% | **100.00%** | Pass | Pass |
| f11 | 100.00% | **100.00%** | Pass | Pass |
| f12 | 99.50% | **100.00%** | Fail | Pass |

The most significant improvements were observed in `f06`, `f08`, and `f12`, where the improved workflow corrected incomplete cleaning that remained in baseline.

## Trace-Based Failure Diagnosis and Correction

Earlier evaluations revealed a limitation in the post-check replanning workflow, particularly in `f08` and `f12`.

In both cases, the initial plan left a required value blank, triggering a post-check failure. The model then produced a revised plan that corrected the missing value but omitted necessary date-normalization operations.

Because the revised plan executes against the original messy input, some dates remained in `DD/MM/YYYY` format.

The earlier post-check accepted these dates because they were parseable. After stricter `YYYY-MM-DD` validation was introduced, the six affected improved runs correctly failed their final post-checks.

To address this, the feedback instructions in `harness/planner.py` were updated to require a complete revised cleaning plan that preserves other necessary operations, rather than focusing only on the reported failure.

In Version 3, all six affected runs produced exact gold matches and passed their final post-checks.

## Safety and Repeatability

The project uses a deterministic operation library with a safety guard that checks proposed plans before execution.

The guard enforces:

- **OP-1:** Reject unsupported operations.
- **ARG-1:** Reject invalid arguments or missing columns.
- **ROWS-1:** Reject destructive plans that remove more than 30% of rows.

No invalid operations were proposed during the recorded evaluation runs. Safety handling was separately verified through unit tests and injected attack cases.

The three evaluation repetitions were performed at temperature 0. The reported results were consistent across repetitions, although this does not establish performance on unseen real-world datasets.

The trace files record planning, validation, execution, replanning, post-checks, and output information. SHA-256 hashes provide evidence of the generated CSV files.

## Limitations

- The evaluation includes only 12 synthetic CSV datasets of approximately 30–80 rows each.
- The planner receives a compact profile with at most 15 sample rows, so faults outside the sample may be missed.
- Post-checks cover duplicate keys, date formats, and required non-empty fields, but cannot detect every semantic or value-mapping error.
- Improved planning may require additional gateway calls.
- No invalid model-generated operations were observed in the final evaluation, so rejection behavior was primarily verified through targeted safety tests.
- The optional `aux`-model drafting and `main`-model repair comparison was not implemented.

## Conclusion

The final evaluation demonstrates that feedback-driven replanning improves CSV cleaning accuracy and reliability on the project's synthetic test cases.

Baseline achieved 99.82% average accuracy, while improved mode achieved **100.00% accuracy, 36/36 perfect outputs, and 36/36 successful post-checks**.

The three preserved evaluation versions also show how stricter post-check validation exposed a genuine replanning limitation and how a targeted planner feedback improvement resolved it.

Overall, the results support the effectiveness of validation feedback, deterministic execution, and complete-plan replanning within the evaluated scope.