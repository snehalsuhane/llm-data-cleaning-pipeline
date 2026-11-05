# CAPSTONE.md -- design report

Keep these headings, in this order (capstone page, section 4).

## Project
ID, title, group, members by roll number and Gitea user.
G09-P17 CSV cleaning planner
 Sno.  | Name           | Id no.   | Gitea User
- M1: Sannidhi Rithika  | 12341900 |`sannidhir`
- M2: Snehal Suhane     | 12342100 |`snehals`
- M3: Harshita Patidar  | 12340920 |`harshitap`
- M4: Sneha Nagmoti     | 12342090 | `snehan`


## Problem

### 1. What We Are Building

We are building a **CSV Cleaning Planner**, an AI-assisted tool that helps users identify issues in CSV files and plan the steps required to clean them.

CSV files are commonly used to store and exchange data, but they often contain problems such as missing values, duplicate records, inconsistent formatting and incorrect data types. Cleaning these files manually can take time, especially when working with large datasets.

Our project aims to make this process easier by allowing an AI agent to inspect a CSV file, understand the problems in it and create a suitable sequence of cleaning operations.

The system will use a controlled set of tools to examine the data and carry out supported cleaning tasks. The goal is to make the cleaning process more organised, reliable and easier to understand.

### 2. Problem Statement and Motivation

Raw CSV data is rarely perfect. It may contain empty cells, repeated rows, inconsistent column names, extra spaces and values stored in the wrong format. These issues can affect data analysis and lead to incorrect results if they are not handled properly.

Currently, users often need to inspect datasets manually and write separate scripts to fix different problems. This can become repetitive and time-consuming, particularly for users who are not familiar with data-cleaning libraries or programming.

We want to address this problem by developing an AI-based planner that can analyse a dataset, identify common data-quality issues and decide which cleaning operations are appropriate.

Our motivation is to explore how AI agents can be used for practical data-processing tasks while keeping their actions controlled and verifiable. Instead of allowing the agent to make unrestricted changes, we plan to use predefined operations and a structured execution process. This will help us make the system more predictable and reduce the chances of unwanted changes to the original data.

### Operations

The CSV Cleaning Planner will use a fixed library of eight deterministic operations:

1. Trim (trim) – Removes leading and trailing whitespace from selected CSV columns.
2. Lowercase (lowercase) – Converts text values in selected columns to lowercase to maintain consistency.
3. Normalise Dates (normalise_dates) – Converts dates written in different formats into one standard date format.
4. Map Values (map_values) – Replaces inconsistent values or different spellings with their corresponding standard values. For example, M, Male and male can be mapped to male.
5. Fill Missing (fill_missing) – Fills missing or empty values in a selected column with a specified value.
6. Cast Number (cast_number) – Converts numeric values written in inconsistent formats into a standard numeric representation.
7. Drop Empty Rows (drop_empty_rows) – Removes rows that contain no data in any column.
8. Dedupe (dedupe) – Identifies and removes duplicate records based on specified key columns.

## Scope
### Minimum scope
| Item                                                                 | Done when                                                                                                             | Status                          |
|----------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------|-----------------------------------|
| 12 messy CSVs from a seeded generator with gold clean versions       | Running data/generate.py twice gives byte-identical files                                                             | not done, 6 of 12 cases written by hand so far |
| 8 operations                                                         | harness/ops.py exposes exactly 8 with a unit test each                                                                | not done                        |
| Plan validation before execution                                     | A test feeds an invalid plan and shows the executor is never called                                                   | not done                        |
| One replan when a post-execution check fails                         | A test with a stub planner leaving duplicate keys shows exactly one replan call with the failures and a replan record in the trace | not done                        |

### Stretch goals attempted
- aux drafts the first plan and main handles the validation retries and the replan; we compare cost (calls and tokens) and cell accuracy against main alone. Status: planned, not started.

## Architecture
Harness loop, tools, models used and why.

## Harness bounds
Step limit, timeout, retries, pacing.

## Safety control
What it blocks, where it sits in code, the cases that test it.

## Evaluation design
Cases, checks, metrics, how the expected answers were written.

### Baseline vs improved
- **Baseline**: one plan call to main per file from the profile; invalid steps are dropped by the validator and the rest are executed; no retries and no replan.
- **Improved**: validation errors go back to main for up to 2 retries; after execution, if a post-check fails (duplicate keys, dates that don't parse, blank cells in required columns), the failures go back for one revised plan, which is validated and executed the same way. Both variants record the SHA-256 of each output file in the result. Expected cost: about 12 calls for baseline and about 48 for improved over 12 files, so 3 repeats of each variant are affordable.

### Metrics
- **Cell-level accuracy**: cells equal to gold divided by gold cells, rows aligned by the gold key; a missing row counts all its cells wrong; extra rows are reported separately.
- **Invalid operations proposed**: steps rejected by the plan validator, summed over all attempts on a file.
- **Plan length**: steps in the executed plan, compared with the reference plan.
- **Calls per file**: planner calls from the trace, retries and replans counted separately.
- **Post-check failures**: files whose output still fails a post-check at the end of the run.

### Case format check
- `eval/check_cases.py` checks every case in `eval/cases/` for the required keys.
- Every plan step uses one of the 8 operations with the right arguments (columns list for trim and lowercase, a single column for normalise_dates, map_values, fill_missing and cast_number, keys list for dedupe, nothing for drop_empty_rows).
- Every row matches its column count.
- Input cells are strings.
- It is run with `python3 eval/check_cases.py`.
- At Checkpoint 1, f02 and f03 pass; f01, f04, f05 and f06 have argument-format or cell-type issues that will be fixed before any results are produced.

## Results
Baseline vs improved, case-by-case table, regressions.

## One failure diagnosed from a trace
Run ID, step, cause, fix.

## Limitations

## Contributions
Per member: what they built, with commit hashes.

## Use of AI assistants
What aider or the gateway models wrote, and how it was checked.
