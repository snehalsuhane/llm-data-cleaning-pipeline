
import csv
import hashlib
import json
import os
import tempfile
import unittest

from unittest.mock import patch

from harness.runner import run_harness
from harness.postcheck import post_check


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
        trace_path = os.path.join("traces", f"{run_id}.jsonl")

        with open(trace_path, "r", encoding="utf-8") as trace_file:
            return [
                json.loads(line)
                for line in trace_file
                if line.strip()
            ]

    def _write_duplicate_input(self):
        path = "duplicate_input.csv"

        with open(
            path,
            "w",
            newline="",
            encoding="utf-8"
        ) as file:
            writer = csv.DictWriter(
                file,
                fieldnames=["name", "age"]
            )
            writer.writeheader()
            writer.writerow({"name": " Alice ", "age": "30"})
            writer.writerow({"name": "Alice", "age": "30"})

        return path

    def _duplicate_case(self):
        return {
            "post_checks": {
                "key_columns": ["name", "age"],
                "date_columns": [],
                "required_columns": []
            }
        }

    def test_successful_run(self):

        def mock_trim(columns, rows):
            for row in rows:
                for column in columns:
                    row[column] = row[column].strip()
            return rows

        def mock_cast_number(column, rows):
            for row in rows:
                row[column] = float(
                    str(row[column]).replace(",", "")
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

        planner_mock.assert_called_once()
        self.assertTrue(os.path.exists(output_path))

        self.assertEqual(
            self.read_output(output_path),
            [
                {"name": "Alice", "age": "30.0"},
                {"name": "Bob", "age": "40.0"}
            ]
        )

        trace = self.read_trace("successful_test")
        events = [record["event"] for record in trace]

        for event in (
            "profile",
            "planning",
            "validation",
            "execution",
            "completed"
        ):
            self.assertIn(event, events)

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

        with open(output_path, "rb") as output_file:
            expected_hash = hashlib.sha256(
                output_file.read()
            ).hexdigest()

        self.assertEqual(
            completed_record["sha256"],
            expected_hash
        )

    def test_baseline_drops_invalid_step_and_executes_valid_step(self):
        def mock_validator(steps, headers, rows):
            return {
                "ok": False,
                "errors": ["Unknown operation 'invalid_op'."],
                "rule": "OP-1",
                "valid_steps": [steps[0]],
                "rejected": [{
                    "index": 1,
                    "rule": "OP-1",
                    "error": "Unknown operation 'invalid_op'."
                }],
            }

        mixed_plan = {
            "steps": [
                {"op": "trim", "args": {"columns": ["name"]}},
                {"op": "invalid_op", "args": {}},
            ],
            "response_id": "mixed_response_id",
        }

        def mock_trim(columns, rows):
            for row in rows:
                for column in columns:
                    row[column] = row[column].strip()
            return rows

        with patch(
            "harness.runner.plan",
            return_value=mixed_plan
        ) as planner_mock, patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ), patch(
            "harness.runner.trim",
            side_effect=mock_trim
        ) as trim_mock:
            output_path = run_harness(
                self.input_csv,
                "mixed_plan_test"
            )

        planner_mock.assert_called_once()
        trim_mock.assert_called_once()
        self.assertIsNotNone(output_path)
        self.assertEqual(
            self.read_output(output_path)[0]["name"],
            "Alice"
        )

        trace = self.read_trace("mixed_plan_test")
        executions = [
            record for record in trace
            if record["event"] == "execution"
        ]
        gates = [
            record for record in trace
            if record["event"] == "gate"
        ]

        self.assertEqual(len(executions), 1)
        self.assertEqual(executions[0]["operation"], "trim")
        self.assertEqual(len(gates), 1)
        self.assertEqual(gates[0]["rule"], "OP-1")

    def test_rows1_rejection_blocks_execution(self):
        def mock_validator(steps, headers, rows):
            return {
                "ok": False,
                "errors": ["Dry run removed too many rows."],
                "rule": "ROWS-1",
                "valid_steps": [],
                "rejected": [{
                    "index": None,
                    "rule": "ROWS-1",
                    "error": "Dry run removed too many rows.",
                }],
            }

        candidate_plan = {
            "steps": [
                {"op": "dedupe", "args": {"keys": ["name"]}}
            ],
            "response_id": "rows1_response_id",
        }

        with patch(
            "harness.runner.plan",
            return_value=candidate_plan
        ) as planner_mock, patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ), patch(
            "harness.runner.dedupe"
        ) as dedupe_mock:
            output_path = run_harness(
                self.input_csv,
                "rows1_block_test"
            )

        planner_mock.assert_called_once()
        dedupe_mock.assert_not_called()
        self.assertIsNone(output_path)

        trace = self.read_trace("rows1_block_test")

        self.assertEqual(
            [
                record for record in trace
                if record["event"] == "execution"
            ],
            []
        )

        self.assertTrue(any(
            record["event"] == "gate"
            and record["rule"] == "ROWS-1"
            for record in trace
        ))
               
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

    def test_improved_mode_stops_after_max_retries(self):

        def mock_validator(steps, headers, rows):
            return {
                "ok": False,
                "errors": ["Invalid plan."],
                "rule": "PLAN-1",
                "valid_steps": [],
                "rejected": [
                    {
                        "index": None,
                        "rule": "PLAN-1",
                        "error": "Invalid plan."
                    }
                ]
            }

        invalid_initial_plan = {
            "steps": [
                {
                    "op": "invalid_op",
                    "args": {}
                }
            ],
            "response_id": "invalid_response_id"
        }

        with patch(
            "harness.runner.plan",
            side_effect=[invalid_initial_plan] * 3
        ) as planner_mock, patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ):
            output_path = run_harness(
                self.input_csv,
                "max_retries_test",
                improved_mode=True
            )

        self.assertEqual(planner_mock.call_count, 3)
        self.assertIsNone(output_path)

        trace = self.read_trace("max_retries_test")

        gate_records = [
            record for record in trace
            if record["event"] == "gate"
        ]

        self.assertEqual(len(gate_records), 3)
        self.assertEqual(gate_records[0]["rule"], "PLAN-1")

        execution_records = [
            record for record in trace
            if record["event"] == "execution"
        ]

        self.assertEqual(len(execution_records), 0)

    def test_baseline_mode_does_not_retry(self):

        def mock_validator(steps, headers, rows):
            return {
                "ok": False,
                "errors": ["Invalid plan."],
                "rule": "PLAN-1",
                "valid_steps": [],
                "rejected": [
                    {
                        "index": None,
                        "rule": "PLAN-1",
                        "error": "Invalid plan."
                    }
                ]
            }

        invalid_initial_plan = {
            "steps": [
                {
                    "op": "invalid_op",
                    "args": {}
                }
            ],
            "response_id": "invalid_response_id"
        }

        with patch(
            "harness.runner.plan",
            return_value=invalid_initial_plan
        ) as planner_mock, patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ):
            output_path = run_harness(
                self.input_csv,
                "baseline_retry_test",
                improved_mode=False
            )

        planner_mock.assert_called_once()
        self.assertIsNone(output_path)

        trace = self.read_trace("baseline_retry_test")

        gate_records = [
            record for record in trace
            if record["event"] == "gate"
        ]

        self.assertEqual(len(gate_records), 1)
        self.assertEqual(gate_records[0]["rule"], "PLAN-1")

        execution_records = [
            record for record in trace
            if record["event"] == "execution"
        ]

        self.assertEqual(len(execution_records), 0)

    def test_improved_mode_post_check_replanning(self):
        duplicate_input = self._write_duplicate_input()

        initial_plan = {
            "steps": [
                {
                    "op": "trim",
                    "args": {"columns": ["name", "age"]}
                }
            ],
            "response_id": "initial_response_id"
        }

        revised_plan = {
            "steps": [
                {
                    "op": "trim",
                    "args": {"columns": ["name", "age"]}
                },
                {
                    "op": "dedupe",
                    "args": {"keys": ["name", "age"]}
                }
            ],
            "response_id": "revised_response_id"
        }

        def validator(steps, headers, rows):
            return {
                "ok": True,
                "errors": [],
                "rule": None
            }

        with patch(
            "harness.runner.plan",
            side_effect=[initial_plan, revised_plan]
        ) as planner_mock, patch(
            "harness.runner._load_validator",
            return_value=validator
        ), patch(
            "harness.runner._load_post_checker",
            return_value=post_check
        ), patch(
            "harness.runner.trim",
            side_effect=lambda columns, rows: [
                {
                    **row,
                    **{
                        col: row[col].strip()
                        for col in columns
                    }
                }
                for row in rows
            ]
        ), patch(
            "harness.runner.dedupe",
            side_effect=lambda keys, rows: [
                row for i, row in enumerate(rows)
                if tuple(row.get(key, "") for key in keys)
                not in {
                    tuple(previous.get(key, "") for key in keys)
                    for previous in rows[:i]
                }
            ]
        ):
            output = run_harness(
                duplicate_input,
                "post_check_replanning_test",
                improved_mode=True,
                case=self._duplicate_case()
            )

        self.assertEqual(planner_mock.call_count, 2)
        self.assertTrue(os.path.exists(output))

        self.assertEqual(
            self.read_output(output),
            [{"name": "Alice", "age": "30"}]
        )

        trace = self.read_trace("post_check_replanning_test")
        events = [record["event"] for record in trace]

        for event in (
            "profile",
            "planning",
            "validation",
            "execution",
            "post_check",
            "replanning",
            "revalidation",
            "completed"
        ):
            self.assertIn(event, events)

        checks = [
            record for record in trace
            if record["event"] == "post_check"
        ]

        self.assertEqual(len(checks), 2)
        self.assertFalse(checks[0]["result"]["ok"])
        self.assertTrue(checks[1]["result"]["ok"])

        replan = next(
            record for record in trace
            if record["event"] == "replanning"
        )

        self.assertEqual(
            replan["previous_response_id"],
            "initial_response_id"
        )

        self.assertTrue(
            any(
                "Duplicate key" in item
                for item in replan["feedback"]
            )
        )

        revalidation = next(
            record for record in trace
            if record["event"] == "revalidation"
        )

        self.assertTrue(revalidation["result"]["ok"])

        executions = [
            record["operation"]
            for record in trace
            if record["event"] == "execution"
        ]

        self.assertEqual(
            executions,
            ["trim", "trim", "dedupe"]
        )

        completed = next(
            record for record in trace
            if record["event"] == "completed"
        )

        with open(output, "rb") as file:
            expected_hash = hashlib.sha256(
                file.read()
            ).hexdigest()

        self.assertEqual(completed["sha256"], expected_hash)
        self.assertEqual(
            completed["response_id"],
            "revised_response_id"
        )

    def test_improved_mode_post_check_replanning_fails_validation(self):
        duplicate_input = self._write_duplicate_input()

        initial_plan = {
            "steps": [
                {
                    "op": "trim",
                    "args": {"columns": ["name", "age"]}
                }
            ],
            "response_id": "initial_response_id"
        }

        invalid_revised_plan = {
            "steps": [
                {
                    "op": "trim",
                    "args": {"columns": ["name", "age"]}
                },
                {
                    "op": "lowercase",
                    "args": {"columns": ["name"]}
                }
            ],
            "response_id": "revised_response_id"
        }

        def validator(steps, headers, rows):
            lowercase_index = next(
                (
                    index
                    for index, step in enumerate(steps)
                    if step.get("op") == "lowercase"
                ),
                None
            )

            if lowercase_index is not None:
                return {
                    "ok": False,
                    "errors": [
                        "The lowercase operation is rejected for this test."
                    ],
                    "rule": "ARG-1",
                    "valid_steps": [],
                    "rejected": [
                        {
                            "index": lowercase_index,
                            "rule": "ARG-1",
                            "error": (
                                "The lowercase operation is rejected "
                                "for this test."
                            )
                        }
                    ]
                }

            return {
                "ok": True,
                "errors": [],
                "rule": None
            }

        with patch(
            "harness.runner.plan",
            side_effect=[initial_plan, invalid_revised_plan]
        ) as planner_mock, patch(
            "harness.runner._load_validator",
            return_value=validator
        ), patch(
            "harness.runner._load_post_checker",
            return_value=post_check
        ), patch(
            "harness.runner.trim",
            side_effect=lambda columns, rows: [
                {
                    **row,
                    **{
                        col: row[col].strip()
                        for col in columns
                    }
                }
                for row in rows
            ]
        ):
            output = run_harness(
                duplicate_input,
                "post_check_replanning_fail_validation_test",
                improved_mode=True,
                case=self._duplicate_case()
            )

        self.assertEqual(planner_mock.call_count, 2)
        self.assertTrue(os.path.exists(output))

        self.assertEqual(
            self.read_output(output),
            [
                {"name": "Alice", "age": "30"},
                {"name": "Alice", "age": "30"}
            ]
        )

        trace = self.read_trace(
            "post_check_replanning_fail_validation_test"
        )

        events = [record["event"] for record in trace]

        for event in (
            "post_check",
            "replanning",
            "revalidation",
            "replan_rejected",
            "completed"
        ):
            self.assertIn(event, events)

        checks = [
            record for record in trace
            if record["event"] == "post_check"
        ]

        self.assertEqual(len(checks), 1)
        self.assertFalse(checks[0]["result"]["ok"])

        revalidation = next(
            record for record in trace
            if record["event"] == "revalidation"
        )

        self.assertFalse(revalidation["result"]["ok"])

        rejected = next(
            record for record in trace
            if record["event"] == "replan_rejected"
        )

        self.assertEqual(
            rejected["response_id"],
            "revised_response_id"
        )

        executions = [
            record["operation"]
            for record in trace
            if record["event"] == "execution"
        ]

        self.assertEqual(executions, ["trim"])

        completed = next(
            record for record in trace
            if record["event"] == "completed"
        )

        with open(output, "rb") as file:
            expected_hash = hashlib.sha256(
                file.read()
            ).hexdigest()

        self.assertEqual(completed["sha256"], expected_hash)


if __name__ == "__main__":
    unittest.main()
