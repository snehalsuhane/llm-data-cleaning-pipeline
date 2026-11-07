import os
import csv
import json
import logging
from typing import List, Dict
from harness.profile import build_profile
from harness.planner import plan
from safety.plan_guard import validate_plan
from harness.ops import execute_step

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

    # Validate the complete plan using validate_plan
    logging.info("Validating plan")
    valid_steps = validate_plan(steps)

    logging.info(f"Valid steps: {valid_steps}")

    # Execute only the steps accepted by the guard using the existing executor/operation functions
    logging.info("Executing valid steps")
    with open(csv_file_path, mode="r", newline="", encoding="utf-8-sig") as csvfile:
        reader = csv.DictReader(csvfile)
        headers = reader.fieldnames

        # Prepare to write the output CSV
        output_csv_path = os.path.join(output_dir, "output.csv")
        with open(output_csv_path, mode="w", newline="", encoding="utf-8-sig") as output_csvfile:
            writer = csv.DictWriter(output_csvfile, fieldnames=headers)
            writer.writeheader()

            for row in reader:
                for step in valid_steps:
                    row = execute_step(step, row)

                writer.writerow(row)

    logging.info(f"Output written to {output_csv_path}")

# Example usage
if __name__ == "__main__":
    run_harness("path/to/input.csv", "test_run_001")
