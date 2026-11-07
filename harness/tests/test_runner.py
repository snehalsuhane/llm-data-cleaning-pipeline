import csv
import hashlib
import json
import os
import tempfile
import unittest

from unittest.mock import patch

from harness.runner import run_harness


class TestRunner(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.old_directory = os.getcwd()
        os.chdir(self.temp_dir.name)

        self.input_csv = "input.csv"

        with open(
            self.input_csv,
            "w",
            newline="",
            encoding="utf-8"
        ) as csvfile:
            writer = csv.DictWriter(
                csvfile,
                fieldnames=["name", "age"]
            )

            writer.writeheader()
            writer.writerow({"name": " Alice ", "age": " 30 "})
            writer.writerow({"name": "Bob", "age": "40"})

        self.mock_plan = {
            "steps": [
                {
                    "op": "trim",
                    "args": {"columns": ["name", "age"]}
                },
                {
                    "op": "cast_number",
                    "args": {"column": "age"}
                }
            ],
            "response_id": "mock_response_id"
        }

    def tearDown(self):
        os.chdir(self.old_directory)
        self.temp_dir.cleanup()

    def read_output(self, path):
        with open(
            path,
            "r",
            newline="",
            encoding="utf-8"
        ) as csvfile:
            return list(csv.DictReader(csvfile))

    def read_trace(self, run_id):
        trace_path = os.path.join(
            "traces",
            f"{run_id}.jsonl"
        )

        with open(trace_path, "r", encoding="utf-8") as trace_file:
            return [
                json.loads(line)
                for line in trace_file
                if line.strip()
            ]

    def test_successful_run(self):

        def mock_trim(columns, rows):
            for row in rows:
                for column in columns:
                    row[column] = row[column].strip()
            return rows

        def mock_cast_number(column, rows):
            for row in rows:
                row[column] = float(
                    row[column].replace(",", "")
                )
            return rows

        def mock_validator(steps, headers, rows):
            self.assertEqual(len(steps), 2)
            self.assertEqual(headers, ["name", "age"])
            self.assertEqual(len(rows), 2)

            return {
                "ok": True,
                "errors": [],
                "rule": None
            }

        with patch(
            "harness.runner.plan",
            return_value=self.mock_plan
        ) as planner_mock, patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ), patch(
            "harness.runner.trim",
            side_effect=mock_trim
        ), patch(
            "harness.runner.cast_number",
            side_effect=mock_cast_number
        ):
            output_path = run_harness(
                self.input_csv,
                "successful_test"
            )

        # Baseline must call the planner exactly once.
        planner_mock.assert_called_once()

        self.assertTrue(os.path.exists(output_path))

        rows = self.read_output(output_path)

        self.assertEqual(
            rows,
            [
                {"name": "Alice", "age": "30.0"},
                {"name": "Bob", "age": "40.0"}
            ]
        )

        trace = self.read_trace("successful_test")
        events = [record["event"] for record in trace]

        self.assertIn("profile", events)
        self.assertIn("planning", events)
        self.assertIn("validation", events)
        self.assertIn("execution", events)
        self.assertIn("completed", events)

        planning_record = next(
            record for record in trace
            if record["event"] == "planning"
        )

        self.assertEqual(
            planning_record["response_id"],
            "mock_response_id"
        )

        completed_record = next(
            record for record in trace
            if record["event"] == "completed"
        )

        expected_hash = hashlib.sha256(
            open(output_path, "rb").read()
        ).hexdigest()

        self.assertEqual(
            completed_record["sha256"],
            expected_hash
        )

    def test_rejected_plan(self):

        def mock_validator(steps, headers, rows):
            return {
                "ok": False,
                "errors": ["Unknown operation 'invalid_op'."],
                "rule": "OP-1"
            }

        rejected_plan = {
            "steps": [
                {
                    "op": "trim",
                    "args": {"columns": ["name"]}
                },
                {
                    "op": "invalid_op",
                    "args": {}
                }
            ],
            "response_id": "rejected_response_id"
        }

        with patch(
            "harness.runner.plan",
            return_value=rejected_plan
        ), patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ):
            with self.assertRaises(ValueError):
                run_harness(
                    self.input_csv,
                    "rejected_test"
                )

        expected_output = os.path.join(
            "eval",
            "results",
            "out",
            "rejected_test",
            "output.csv"
        )

        self.assertFalse(os.path.exists(expected_output))

        trace = self.read_trace("rejected_test")

        gate_records = [
            record for record in trace
            if record["event"] == "gate"
        ]

        self.assertEqual(len(gate_records), 1)
        self.assertFalse(gate_records[0]["accepted"])
        self.assertEqual(gate_records[0]["rule"], "OP-1")

        error_records = [
            record for record in trace
            if record["event"] == "error"
        ]

        self.assertEqual(len(error_records), 1)

    def test_step_limit(self):

        too_many_steps_plan = {
            "steps": [
                {
                    "op": "trim",
                    "args": {"columns": ["name"]}
                }
                for _ in range(9)
            ],
            "response_id": "step_limit_response"
        }

        with patch(
            "harness.runner.plan",
            return_value=too_many_steps_plan
        ):
            with self.assertRaises(ValueError):
                run_harness(
                    self.input_csv,
                    "step_limit_test"
                )

        trace = self.read_trace("step_limit_test")

        gate_record = next(
            record for record in trace
            if record["event"] == "gate"
        )

        self.assertEqual(gate_record["rule"], "STEP-LIMIT")
        self.assertFalse(gate_record["accepted"])


if __name__ == "__main__":
    unittest.main()