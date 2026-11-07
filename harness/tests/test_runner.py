import os
import csv
import json
import logging
from unittest.mock import patch, MagicMock
from harness.runner import run_harness

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def test_run_harness():
    # Create a temporary CSV file for testing
    input_csv_path = "temp_input.csv"
    with open(input_csv_path, mode="w", newline="", encoding="utf-8-sig") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=["name", "age"])
        writer.writeheader()
        writer.writerow({"name": " Alice ", "age": " 30 "})
        writer.writerow({"name": "Bob", "age": "40"})

    # Mock the plan function to return a predefined plan
    mock_plan = {
        "steps": [
            {"op": "trim", "args": {"columns": ["name", "age"]}},
            {"op": "cast_number", "args": {"column": "age"}}
        ],
        "response_id": "mock_response_id"
    }

    # Mock the validate_plan function to accept all steps
    def mock_validate_plan(steps):
        return steps

    # Run the harness with the mock data
    with patch("harness.planner.plan", return_value=mock_plan):
        with patch("safety.plan_guard.validate_plan", side_effect=mock_validate_plan):
            run_harness(input_csv_path, "test_run_001")

    # Check the output CSV file
    output_csv_path = "eval/results/out/test_run_001/output.csv"
    with open(output_csv_path, mode="r", newline="", encoding="utf-8-sig") as csvfile:
        reader = csv.DictReader(csvfile)
        rows = list(reader)

    assert rows == [
        {"name": "Alice", "age": "30"},
        {"name": "Bob", "age": "40"}
    ]

    # Clean up the temporary CSV file
    os.remove(input_csv_path)

# Run the test
if __name__ == "__main__":
    test_run_harness()
