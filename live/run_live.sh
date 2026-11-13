#!/usr/bin/env bash
# Live-run entry point (capstone page, section 2): runs 2 or 3 cases from
# live/cases.json in under 2.5 minutes, at most 20 model calls, prints the
# run ID and writes traces/<run_id>.jsonl. Replace the line below.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m live.run_live "$@"
