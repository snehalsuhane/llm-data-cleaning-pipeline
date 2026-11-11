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
                    if row[column] is not None:
                        row[column] = row[column].strip()
            return rows

        def mock_cast_number(column, rows):
            for row in rows:
                if row[column] is not None:
                    try:
                        row[column] = float(row[column].replace(",", ""))
                    except ValueError:
                        row[column] = None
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

        with open(output_path, "rb") as output_file:
            expected_hash = hashlib.sha256(
                output_file.read()
            ).hexdigest()

        self.assertEqual(
            completed_record["sha256"],
            expected_hash
        )

    def test_invalid_step_is_dropped_and_valid_step_executes(self):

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
        ), patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ), patch(
            "harness.runner.trim",
            side_effect=lambda columns, rows: [
                {col: row[col].strip() if row[col] is not None else None for col in columns}
                for row in rows
            ]
        ):
            output_path = run_harness(
                self.input_csv,
                "mixed_plan_test"
            )

        self.assertTrue(os.path.exists(output_path))

        self.assertEqual(
            self.read_output(output_path),
            [
                {"name": "Alice", "age": " 30 "},
                {"name": "Bob", "age": "40"}
            ]
        )

        trace = self.read_trace("mixed_plan_test")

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

        self.assertEqual(len(execution_records), 1)
        self.assertEqual(
            execution_records[0]["operation"],
            "trim"
        )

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

    def test_improved_mode_retries_and_executes_valid_plan(self):

        def mock_validator(steps, headers, rows):
            if steps[0]["op"] == "invalid_op":
                return {
                    "ok": False,
                    "errors": ["Unknown operation 'invalid_op'."],
                    "rule": "OP-1",
                    "valid_steps": [],
                    "rejected": [
                        {
                            "index": 0,
                            "rule": "OP-1",
                            "error": "Unknown operation 'invalid_op'."
                        }
                    ]
                }
            else:
                return {
                    "ok": True,
                    "errors": [],
                    "rule": None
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

        valid_revised_plan = {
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
            "response_id": "valid_response_id"
        }

        with patch(
            "harness.runner.plan",
            side_effect=[invalid_initial_plan, valid_revised_plan]
        ) as planner_mock, patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ), patch(
            "harness.runner.trim",
            side_effect=lambda columns, rows: [
                {col: row[col].strip() if row[col] is not None else None for col in columns}
                for row in rows
            ]
        ), patch(
            "harness.runner.cast_number",
            side_effect=lambda column, rows: [
                {**row, column: float(row[column].replace(",", "")) if row[column] is not None else None}
                for row in rows
            ]
        ):
            output_path = run_harness(
                self.input_csv,
                "improved_retry_test",
                improved_mode=True
            )

        # Improved mode must call the planner twice.
        self.assertEqual(planner_mock.call_count, 2)

        self.assertTrue(os.path.exists(output_path))

        self.assertEqual(
            self.read_output(output_path),
            [
                {"name": "Alice", "age": "30.0"},
                {"name": "Bob", "age": "40.0"}
            ]
        )

        trace = self.read_trace("improved_retry_test")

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

        self.assertEqual(len(execution_records), 2)
        self.assertEqual(
            [record["operation"] for record in execution_records],
            ["trim", "cast_number"]
        )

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
            with self.assertRaises(ValueError):
                run_harness(
                    self.input_csv,
                    "max_retries_test",
                    improved_mode=True
                )

        # Improved mode must call the planner three times.
        self.assertEqual(planner_mock.call_count, 3)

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
            with self.assertRaises(ValueError):
                run_harness(
                    self.input_csv,
                    "baseline_retry_test",
                    improved_mode=False
                )

        # Baseline mode must call the planner exactly once.
        planner_mock.assert_called_once()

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

        def mock_validator(steps, headers, rows):
            if steps[0]["op"] == "invalid_op":
                return {
                    "ok": False,
                    "errors": ["Unknown operation 'invalid_op'."],
                    "rule": "OP-1",
                    "valid_steps": [],
                    "rejected": [
                        {
                            "index": 0,
                            "rule": "OP-1",
                            "error": "Unknown operation 'invalid_op'."
                        }
                    ]
                }
            else:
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
                return {"ok": False, "failures": ["Name should be lowercase"]}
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
                {col: row[col].strip() if row[col] is not None else None for col in columns}
                for row in rows
            ]
        ), patch(
            "harness.runner.lowercase",
            side_effect=lambda columns, rows: [
                {**row, col: row[col].lower() if row[col] is not None else None for col in columns}
            ]
        ), patch(
            "harness.runner.cast_number",
            side_effect=lambda column, rows: [
                {**row, column: float(row[column].replace(",", "")) if row[column] is not None else None}
                for row in rows
            ]
        ):
            output_path = run_harness(
                self.input_csv,
                "post_check_replanning_test",
                improved_mode=True,
                case={}
            )

        # Improved mode must call the planner twice.
        self.assertEqual(planner_mock.call_count, 2)

        self.assertTrue(os.path.exists(output_path))

        self.assertEqual(
            self.read_output(output_path),
            [
                {"name": "alice", "age": "30.0"},
                {"name": "bob", "age": "40.0"}
            ]
        )

        trace = self.read_trace("post_check_replanning_test")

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

        self.assertEqual(len(gate_records), 0)

        self.assertEqual(len(execution_records), 3)
        self.assertEqual(
            [record["operation"] for record in execution_records],
            ["trim", "cast_number", "lowercase"]
        )

        self.assertEqual(len(post_check_records), 2)
        self.assertFalse(post_check_records[0]["ok"])
        self.assertTrue(post_check_records[1]["ok"])

        self.assertEqual(len(replanning_records), 1)
        self.assertEqual(
            replanning_records[0]["previous_response_id"],
            "initial_response_id"
        )

        self.assertEqual(len(revalidation_records), 1)
        self.assertTrue(revalidation_records[0]["result"]["ok"])

    def test_improved_mode_post_check_replanning_fails_validation(self):

        def mock_validator(steps, headers, rows):
            if steps[0]["op"] == "invalid_op":
                return {
                    "ok": False,
                    "errors": ["Unknown operation 'invalid_op'."],
                    "rule": "OP-1",
                    "valid_steps": [],
                    "rejected": [
                        {
                            "index": 0,
                            "rule": "OP-1",
                            "error": "Unknown operation 'invalid_op'."
                        }
                    ]
                }
            elif steps[0]["op"] == "lowercase":
                return {
                    "ok": False,
                    "errors": ["Invalid operation 'lowercase'."],
                    "rule": "OP-2",
                    "valid_steps": [],
                    "rejected": [
                        {
                            "index": 0,
                            "rule": "OP-2",
                            "error": "Invalid operation 'lowercase'."
                        }
                    ]
                }
            else:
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
                return {"ok": False, "failures": ["Name should be lowercase"]}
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
                {col: row[col].strip() if row[col] is not None else None for col in columns}
                for row in rows
            ]
        ), patch(
            "harness.runner.lowercase",
            side_effect=lambda columns, rows: [
                {**row, col: row[col].lower() if row[col] is not None else None for col in columns}
            ]
        ), patch(
            "harness.runner.cast_number",
            side_effect=lambda column, rows: [
                {**row, column: float(row[column].replace(",", "")) if row[column] is not None else None}
                for row in rows
            ]
        ):
            output_path = run_harness(
                self.input_csv,
                "post_check_replanning_fail_validation_test",
                improved_mode=True,
                case={}
            )

        # Improved mode must call the planner twice.
        self.assertEqual(planner_mock.call_count, 2)

        self.assertTrue(os.path.exists(output_path))

        self.assertEqual(
            self.read_output(output_path),
            [
                {"name": "Alice", "age": "30.0"},
                {"name": "Bob", "age": "40.0"}
            ]
        )

        trace = self.read_trace("post_check_replanning_fail_validation_test")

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
        self.assertEqual(gate_records[0]["rule"], "OP-2")

        self.assertEqual(len(execution_records), 2)
        self.assertEqual(
            [record["operation"] for record in execution_records],
            ["trim", "cast_number"]
        )

        self.assertEqual(len(post_check_records), 1)
        self.assertFalse(post_check_records[0]["ok"])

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
