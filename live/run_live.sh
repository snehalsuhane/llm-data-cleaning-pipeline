#!/usr/bin/env bash
# P17 live-run entry point.
# Runs two selected CSV cases in improved mode.
# The P17 handout allows at most eight model calls.
# Prints the run ID and saves the combined JSONL trace and results.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m live.run_live "$@"
