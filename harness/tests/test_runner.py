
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

        with open(output_path, "rb") as output_file:
            expected_hash = hashlib.sha256(
                output_file.read()
            ).hexdigest()

        self.assertEqual(
            completed_record["sha256"],
            expected_hash
        )

    def test_rejected_plan_never_reaches_executor(self):

        def mock_validator(steps, headers, rows):
            return {
                "ok": False,
                "errors": ["Unknown operation 'invalid_op'."],
                "rule": "OP-1",
                "valid_steps": [
                    {
                        "op": "trim",
                        "args": {"columns": ["name"]}
                    }
                ],
                "rejected": [
                    {
                        "index": 1,
                        "rule": "OP-1",
                        "error": "Unknown operation 'invalid_op'."
                    }
                ]
            }

        mixed_plan = {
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
            "response_id": "mixed_response_id"
        }

        with patch(
            "harness.runner.plan",
            return_value=mixed_plan
        ) as planner_mock, patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ), patch(
            "harness.runner.trim"
        ) as trim_mock:

            output_path = run_harness(
                self.input_csv,
                "rejected_plan_test"
            )

        planner_mock.assert_called_once()
        self.assertIsNone(output_path)
        trim_mock.assert_not_called()

        trace = self.read_trace("rejected_plan_test")

        gate_records = [
            record for record in trace
            if record["event"] == "gate"
        ]

        execution_records = [
            record for record in trace
            if record["event"] == "execution"
        ]

        self.assertEqual(len(gate_records), 1)
        self.assertEqual(gate_records[0]["rule"], "OP-1")
        self.assertEqual(len(execution_records), 0)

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

        duplicate_input_csv = "duplicate_input.csv"

        with open(
            duplicate_input_csv,
            "w",
            newline="",
            encoding="utf-8"
        ) as csvfile:
            writer = csv.DictWriter(
                csvfile,
                fieldnames=["name", "age"]
            )
            writer.writeheader()
            writer.writerow({"name": "Alice", "age": "30"})
            writer.writerow({"name": "Alice", "age": "30"})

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
                    "op": "dedupe",
                    "args": {"keys": ["name", "age"]}
                }
            ],
            "response_id": "revised_response_id"
        }

        def mock_post_check(rows, case):
            errors = []
            seen_keys = set()
            for row in rows:
                key = tuple(row[key_col] for key_col in case["key_columns"])
                if key in seen_keys:
                    errors.append(f"Duplicate key found: {key}")
                seen_keys.add(key)
            return errors

        with patch(
            "harness.runner.plan",
            side_effect=[initial_plan, revised_plan]
        ) as planner_mock, patch(
            "harness.runner._load_validator",
            return_value=lambda steps, headers, rows: {
                "ok": True,
                "errors": [],
                "rule": None
            }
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
        ), patch(
            "harness.runner.post_check",
            side_effect=mock_post_check
        ):
            output_path = run_harness(
                duplicate_input_csv,
                "improved_mode_test",
                improved_mode=True,
                case={
                    "post_checks": {
                        "key_columns": ["name", "age"],
                        "date_columns": [],
                        "required_columns": []
                    }
                }
            )

        self.assertEqual(planner_mock.call_count, 2)
        self.assertTrue(os.path.exists(output_path))

        rows = self.read_output(output_path)

        self.assertEqual(
            rows,
            [
                {"name": "Alice", "age": "30"}
            ]
        )

        trace = self.read_trace("improved_mode_test")
        events = [record["event"] for record in trace]

        self.assertIn("profile", events)
        self.assertIn("planning", events)
        self.assertIn("validation", events)
        self.assertIn("execution", events)
        self.assertIn("post_check", events)
        self.assertIn("replanning", events)
        self.assertIn("revalidation", events)
        self.assertIn("completed", events)

        planning_records = [
            record for record in trace
            if record["event"] == "planning"
        ]

        self.assertEqual(
            planning_records[0]["response_id"],
            "initial_response_id"
        )

        execution_records = [
            record for record in trace
            if record["event"] == "execution"
        ]

        self.assertEqual(
            [record["operation"] for record in execution_records],
            ["trim", "dedupe"]
        )

        post_check_records = [
            record for record in trace
            if record["event"] == "post_check"
        ]

        self.assertEqual(len(post_check_records), 2)
        self.assertFalse(post_check_records[0]["result"]["ok"])
        self.assertTrue(post_check_records[1]["result"]["ok"])

        replanning_records = [
            record for record in trace
            if record["event"] == "replanning"
        ]

        self.assertEqual(len(replanning_records), 1)
        self.assertEqual(
            replanning_records[0]["previous_response_id"],
            "initial_response_id"
        )

        revalidation_records = [
            record for record in trace
            if record["event"] == "revalidation"
        ]

        self.assertEqual(len(revalidation_records), 1)
        self.assertTrue(revalidation_records[0]["result"]["ok"])

    def test_improved_mode_post_check_replanning_fails_validation(self):

        def mock_validator(steps, headers, rows):
            self.assertEqual(headers, ["name", "age"])
            self.assertEqual(len(rows), 2)

            if len(steps) > 1 and steps[1]["op"] == "lowercase":
                return {
                    "ok": False,
                    "errors": [
                        "Lowercase operation not allowed at index 1."
                    ],
                    "rule": "OP-INDEX-1",
                    "valid_steps": [],
                    "rejected": [
                        {
                            "index": 1,
                            "rule": "OP-INDEX-1",
                            "error": (
                                "Lowercase operation not allowed "
                                "at index 1."
                            )
                        }
                    ]
                }

            return {
                "ok": True,
                "errors": [],
                "rule": None
            }

        initial_plan = {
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
            "response_id": "initial_response_id"
        }

        revised_plan = {
            "steps": [
                {
                    "op": "trim",
                    "args": {"columns": ["name", "age"]}
                },
                {
                    "op": "lowercase",
                    "args": {"columns": ["name"]}
                },
                {
                    "op": "cast_number",
                    "args": {"column": "age"}
                }
            ],
            "response_id": "revised_response_id"
        }

        def mock_post_checker(rows, case):
            if rows[0]["name"] == "Alice":
                return {
                    "ok": False,
                    "failures": ["Name should be lowercase"]
                }
            return {"ok": True}

        with patch(
            "harness.runner.plan",
            side_effect=[initial_plan, revised_plan]
        ) as planner_mock, patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ), patch(
            "harness.runner._load_post_checker",
            return_value=mock_post_checker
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
            "harness.runner.cast_number",
            side_effect=lambda column, rows: [
                {
                    **row,
                    column: float(
                        str(row[column]).replace(",", "")
                    )
                }
                for row in rows
            ]
        ):
            output_path = run_harness(
                self.input_csv,
                "post_check_replanning_fail_validation_test",
                improved_mode=True,
                case={}
            )

        self.assertEqual(planner_mock.call_count, 2)
        self.assertTrue(os.path.exists(output_path))

        self.assertEqual(
            self.read_output(output_path),
            [
                {"name": "Alice", "age": "30.0"},
                {"name": "Bob", "age": "40.0"}
            ]
        )

        trace = self.read_trace(
            "post_check_replanning_fail_validation_test"
        )

        gate_records = [
            record for record in trace
            if record["event"] == "gate"
        ]

        execution_records = [
            record for record in trace
            if record["event"] == "execution"
        ]

        post_check_records = [
            record for record in trace
            if record["event"] == "post_check"
        ]

        replanning_records = [
            record for record in trace
            if record["event"] == "replanning"
        ]

        revalidation_records = [
            record for record in trace
            if record["event"] == "revalidation"
        ]

        replan_rejected_records = [
            record for record in trace
            if record["event"] == "replan_rejected"
        ]

        self.assertEqual(len(gate_records), 1)
        self.assertEqual(gate_records[0]["rule"], "OP-INDEX-1")

        self.assertEqual(len(execution_records), 2)

        self.assertEqual(
            [record["operation"] for record in execution_records],
            ["trim", "cast_number"]
        )

        self.assertEqual(len(post_check_records), 1)
        self.assertFalse(post_check_records[0]["result"]["ok"])

        self.assertEqual(len(replanning_records), 1)
        self.assertEqual(
            replanning_records[0]["previous_response_id"],
            "initial_response_id"
        )

        self.assertEqual(len(revalidation_records), 1)
        self.assertFalse(revalidation_records[0]["result"]["ok"])

        self.assertEqual(len(replan_rejected_records), 1)
        self.assertEqual(
            replan_rejected_records[0]["response_id"],
            "revised_response_id"
        )


        # Assertions for the new test
        self.assertEqual(len(planning_records), 2, "Planner should be called exactly twice.")

        post_check_record = next(
            record for record in trace
            if record["event"] == "post_check"
        )

        self.assertIn("Duplicate key found", post_check_record["details"]["errors"][0], "Post-check should detect duplicate-key failure.")

        replan_records = [
            record for record in trace
            if record["event"] == "replan"
        ]

        self.assertEqual(len(replan_records), 1, "Trace should contain exactly one replan event.")

        second_planner_call_feedback = planner_mock.call_args_list[1][0][1]

        self.assertIsNotNone(second_planner_call_feedback, "Second planner call should receive feedback.")
        self.assertIn("Duplicate key found", second_planner_call_feedback[0], "Feedback should include duplicate-key failure.")

        validation_after_replan_records = [
            record for record in trace
            if record["event"] == "validation" and record["details"]["after_replan"]
        ]

        self.assertEqual(len(validation_after_replan_records), 1, "Validation should occur after replanning.")

        dedupe_execution_record = next(
            record for record in trace
            if record["event"] == "execution" and record["details"]["step"]["op"] == "dedupe"
        )

        self.assertIsNotNone(dedupe_execution_record, "Dedupe operation should execute.")

        final_rows = self.read_output(output_path)

        seen_keys = set()
        for row in final_rows:
            key = tuple(row[key_col] for key_col in ["name", "age"])
            self.assertNotIn(key, seen_keys, "Final CSV should contain no duplicate keys.")
            seen_keys.add(key)

if __name__ == "__main__":
    unittest.main()
