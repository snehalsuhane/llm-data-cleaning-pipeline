import os
import csv
import json
import logging
from typing import List, Dict
from harness.profile import build_profile
from harness.planner import plan
from safety.plan_guard import validate_plan
from harness.ops import (
    trim,
    lowercase,
    normalise_dates,
    map_values,
    fill_missing,
    cast_number,
    drop_empty_rows,
    dedupe
)

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def run_harness(csv_file_path: str, run_id: str):
    # Ensure the output directory exists
    output_dir = f"eval/results/out/{run_id}"
    os.makedirs(output_dir, exist_ok=True)

    # Load the complete input CSV and generate its profile
    logging.info(f"Building profile for {csv_file_path}")
    profile = build_profile(csv_file_path)

    # Obtain a plan using plan(profile, None)
    logging.info("Generating plan")
    plan_result = plan(profile, None)
    response_id = plan_result["response_id"]
    steps = plan_result["steps"]

    logging.info(f"Plan generated with response ID: {response_id}")

    # Load the complete CSV data
    with open(csv_file_path, mode="r", newline="", encoding="utf-8-sig") as csvfile:
        reader = csv.DictReader(csvfile)
        headers = reader.fieldnames
        rows = list(reader)

    # Validate the complete plan using validate_plan
    logging.info("Validating plan")
    validation_result = validate_plan(steps, headers, rows)

    if not validation_result["ok"]:
        logging.error(f"Plan validation failed: {validation_result['errors']}")
        return

    logging.info(f"Plan validation passed with rule: {validation_result['rule']}")

    # Execute the valid steps
    logging.info("Executing valid steps")
    for step in steps:
        op = step.get("op")
        args = step.get("args", {})

        if op == "trim":
            columns = args.get("columns", [])
            rows = trim(columns, rows)

        elif op == "lowercase":
            columns = args.get("columns", [])
            rows = lowercase(columns, rows)

        elif op == "normalise_dates":
            column = args.get("column")
            rows = normalise_dates(column, rows)

        elif op == "map_values":
            column = args.get("column")
            mapping = args.get("mapping", {})
            rows = map_values(column, mapping, rows)

        elif op == "fill_missing":
            column = args.get("column")
            value = args.get("value")
            rows = fill_missing(column, value, rows)

        elif op == "cast_number":
            column = args.get("column")
            rows = cast_number(column, rows)

        elif op == "drop_empty_rows":
            rows = drop_empty_rows(rows)

        elif op == "dedupe":
            keys = args.get("keys", [])
            rows = dedupe(keys, rows)

        else:
            logging.error(f"Unknown operation '{op}' in plan.")
            continue

    # Write the output CSV file
    logging.info("Writing output CSV")
    output_csv_path = os.path.join(output_dir, "output.csv")
    with open(output_csv_path, mode="w", newline="", encoding="utf-8-sig") as output_csvfile:
        writer = csv.DictWriter(output_csvfile, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)

    logging.info(f"Output written to {output_csv_path}")

# Example usage
if __name__ == "__main__":
    run_harness("path/to/input.csv", "test_run_001")
