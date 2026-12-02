# LLM-Powered CSV Cleaning Planner

An AI-assisted data quality pipeline that uses an LLM to propose structured cleaning plans while deterministic Python operations validate and execute them. The model never receives unrestricted code execution capability.

## Architecture

```mermaid
flowchart TD
    A[Input CSV] --> B[Data profiling]
    B --> C[LLM JSON planner]
    C --> D{Plan safety guard}
    D -->|Accepted| E[Deterministic execution]
    D -->|Rejected: improved mode| C
    E --> F{Post-execution checks}
    F -->|Failure: improved mode| C
    F -->|Completed| G[Output CSV and trace]
    G --> H[Benchmark scoring against gold data]
```

The improved workflow bounds retries and permits one post-check-triggered replan. Revised plans execute against the original input. Baseline mode uses a single planner call without feedback retries. A completed output does not necessarily mean all post-checks passed.

## Features

- Compact CSV profiles with column statistics, inferred types and up to 15 sample rows.
- Structured JSON plans with at most eight steps selected from a fixed operation library.
- Deterministic transformations: `trim`, `lowercase`, `normalise_dates`, `map_values`, `fill_missing`, `cast_number`, `drop_empty_rows`, `dedupe`.
- Safety checks for unsupported operations, invalid arguments and plans removing more than 30% of input rows.
- Post-checks for duplicate keys, required fields and date formatting when case metadata is supplied.
- JSONL execution traces, output SHA-256 hashes, reproducible synthetic data and automated scoring.

## Benchmark results

Recorded academic benchmark: 12 seeded synthetic datasets, three repetitions per mode (72 runs total), using the original institutional gateway model at temperature 0.

| Metric | Baseline | Improved |
|---|---:|---:|
| Mean cell accuracy | 99.82% | 100.00% |
| Exact gold matches | 27/36 | 36/36 |
| Post-check passes | 27/36 | 36/36 |
| Average model calls per run | 1.00 | 1.25 |

See [evaluation methodology and results](docs/evaluation.md) and [recorded per-run scores](docs/benchmark-results.json). These are historical results on synthetic data, not a guarantee for other models or unseen datasets.

## Getting started

Requires Python 3.10+ (Linux/macOS recommended; the harness uses POSIX signals).

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
python -m eval.check_cases
```

Tests and case validation do not require an API key. To run live inference, configure a provider supporting the OpenAI-compatible chat completions API:

```bash
cp .env.example .env
# Edit .env with your provider's base URL, API key and model name.
set -a
source .env
set +a
bash live/run_live.sh
```

The example uses the standard OpenAI API base URL; choose a model your provider supports. The default model name `main` is retained for compatibility with the original gateway. The `.env` file is ignored by Git. The program reads shell environment variables, not dotenv files automatically.

To regenerate the benchmark inputs and run the complete evaluation (incurs API calls):

```bash
python -m data.generate
REPETITIONS=3 python -m eval.run_eval
python -m eval.split_results
```

Generated outputs and scores are saved in `eval/results/`; execution traces are saved in `traces/`. These directories are ignored by Git. Run benchmarks in a fresh working directory or remove previous generated outputs before repeating run IDs.

## Repository structure

```text
harness/     CSV profiling, planning, execution, checks and tests
safety/      Plan guard and safety tests
data/        Seeded generator and synthetic input/gold CSVs
eval/        Benchmark cases, scoring and evaluation runner
live/        Small live benchmark demonstration
docs/        Historical benchmark report and compact per-run results
```

## Limitations

The benchmark covers small synthetic datasets and cannot establish performance on real-world data. Profiling may miss faults outside the sampled rows. Post-checks cannot detect every semantic error, and the planner sends profile/sample data to the configured provider. Do not send sensitive or regulated data without appropriate authorization and safeguards.