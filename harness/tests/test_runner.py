import csv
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
        ) as f:
            writer = csv.DictWriter(f, fieldnames=["name", "age"])
            writer.writeheader()
            writer.writerow({"name": " Alice ", "age": " 30 "})
            writer.writerow({"name": "Bob", "age": "40"})

    def tearDown(self):
        os.chdir(self.old_directory)
        self.temp_dir.cleanup()

    def read_output(self, file_path):
        with open(file_path, "r", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def read_trace(self, case_id):
        trace_path = os.path.join(
            "traces",
            f"{case_id}.jsonl"
        )

        records = []

        with open(trace_path, "r", encoding="utf-8") as f:
            for line in f:
                records.append(json.loads(line))

        return records

    def test_run_harness_happy_path(self):

        def mock_validator(steps, headers, rows):
            return {
                "ok": True,
                "errors": [],
                "rule": None
            }

        valid_plan = {
            "steps": [
                {
                    "op": "trim",
                    "args": {"columns": ["name"]}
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
            return_value=valid_plan
        ), patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ), patch(
            "harness.runner.trim",
            side_effect=lambda columns, rows: [
                {**row, col: row[col].strip() for col in columns}
                for row in rows
            ]
        ), patch(
            "harness.runner.cast_number",
            side_effect=lambda column, rows: [
                {**row, column: float(row[column].replace(",", ""))}
                for row in rows
            ]
        ):
            output_path = run_harness(
                self.input_csv,
                "happy_path_test"
            )

        self.assertTrue(os.path.exists(output_path))

        self.assertEqual(
            self.read_output(output_path),
            [
                {"name": "Alice", "age": "30.0"},
                {"name": "Bob", "age": "40.0"}
            ]
        )

        trace = self.read_trace("happy_path_test")

        gate_records = [
            record for record in trace
            if record["event"] == "gate"
        ]

        execution_records = [
            record for record in trace
            if record["event"] == "execution"
        ]

        self.assertEqual(len(gate_records), 0)
        self.assertEqual(len(execution_records), 2)

    def test_invalid_plan_is_rejected(self):

        def mock_validator(steps, headers, rows):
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

        invalid_plan = {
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
            return_value=invalid_plan
        ), patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ):
            with self.assertRaises(RuntimeError):
                run_harness(
                    self.input_csv,
                    "invalid_plan_test"
                )

        trace = self.read_trace("invalid_plan_test")

        gate_records = [
            record for record in trace
            if record["event"] == "gate"
        ]

        self.assertEqual(len(gate_records), 1)
        self.assertEqual(gate_records[0]["rule"], "OP-1")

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
                {**row, col: row[col].strip() for col in columns}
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

    def test_improved_mode_replanning_on_invalid_plan(self):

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
            "response_id": "initial_response_id"
        }

        revised_plan = {
            "steps": [
                {
                    "op": "trim",
                    "args": {"columns": ["name"]}
                },
                {
                    "op": "cast_number",
                    "args": {"column": "age"}
                }
            ],
            "response_id": "revised_response_id"
        }

        with patch(
            "harness.runner.plan",
            side_effect=[invalid_initial_plan, revised_plan]
        ) as planner_mock, patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ), patch(
            "harness.runner.trim",
            side_effect=lambda columns, rows: [
                {**row, col: row[col].strip() for col in columns}
                for row in rows
            ]
        ), patch(
            "harness.runner.cast_number",
            side_effect=lambda column, rows: [
                {**row, column: float(row[column].replace(",", ""))}
                for row in rows
            ]
        ):
            output_path = run_harness(
                self.input_csv,
                "improved_retry_test",
                improved_mode=True
            )

        self.assertTrue(os.path.exists(output_path))

        self.assertEqual(
            self.read_output(output_path),
            [
                {"name": "Alice", "age": "30.0"},
                {"name": "Bob", "age": "40.0"}
            ]
        )

        # Improved mode must call the planner twice.
        self.assertEqual(planner_mock.call_count, 2)

        trace = self.read_trace("improved_retry_test")

        gate_records = [
            record for record in trace
            if record["event"] == "gate"
        ]

        replanning_records = [
            record for record in trace
            if record["event"] == "replanning"
        ]

        execution_records = [
            record for record in trace
            if record["event"] == "execution"
        ]

        self.assertEqual(len(gate_records), 1)
        self.assertEqual(len(replanning_records), 1)

        self.assertEqual(
            replanning_records[0]["previous_response_id"],
            "initial_response_id"
        )

        self.assertEqual(len(execution_records), 2)

    def test_post_checker_passing(self):

        def mock_validator(steps, headers, rows):
            return {
                "ok": True,
                "errors": [],
                "rule": None
            }

        def mock_post_checker(rows, case):
            return {
                "ok": True
            }

        valid_plan = {
            "steps": [
                {
                    "op": "trim",
                    "args": {"columns": ["name"]}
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
            return_value=valid_plan
        ), patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ), patch(
            "harness.runner._load_post_checker",
            return_value=mock_post_checker
        ), patch(
            "harness.runner.trim",
            side_effect=lambda columns, rows: [
                {**row, col: row[col].strip() for col in columns}
                for row in rows
            ]
        ), patch(
            "harness.runner.cast_number",
            side_effect=lambda column, rows: [
                {**row, column: float(row[column].replace(",", ""))}
                for row in rows
            ]
        ):
            output_path = run_harness(
                self.input_csv,
                "post_check_pass_test",
                case={}
            )

        self.assertTrue(os.path.exists(output_path))

        trace = self.read_trace("post_check_pass_test")

        post_check_records = [
            record for record in trace
            if record["event"] == "post_check"
        ]

        self.assertEqual(len(post_check_records), 1)
        self.assertTrue(post_check_records[0]["ok"])

    def test_post_checker_failing(self):

        def mock_validator(steps, headers, rows):
            return {
                "ok": True,
                "errors": [],
                "rule": None
            }

        def mock_post_checker(rows, case):
            return {
                "ok": False,
                "failures": ["Name should be lowercase"]
            }

        valid_plan = {
            "steps": [
                {
                    "op": "trim",
                    "args": {"columns": ["name"]}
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
            return_value=valid_plan
        ), patch(
            "harness.runner._load_validator",
            return_value=mock_validator
        ), patch(
            "harness.runner._load_post_checker",
            return_value=mock_post_checker
        ), patch(
            "harness.runner.trim",
            side_effect=lambda columns, rows: [
                {**row, col: row[col].strip() for col in columns}
                for row in rows
            ]
        ), patch(
            "harness.runner.cast_number",
            side_effect=lambda column, rows: [
                {**row, column: float(row[column].replace(",", ""))}
                for row in rows
            ]
        ):
            output_path = run_harness(
                self.input_csv,
                "post_check_fail_test",
                case={}
            )

        self.assertTrue(os.path.exists(output_path))

        trace = self.read_trace("post_check_fail_test")

        post_check_records = [
            record for record in trace
            if record["event"] == "post_check"
        ]

        self.assertEqual(len(post_check_records), 1)
        self.assertFalse(post_check_records[0]["ok"])
        self.assertEqual(
            post_check_records[0]["failures"],
            ["Name should be lowercase"]
        )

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
                {**row, col: row[col].strip() for col in columns}
                for row in rows
            ]
        ), patch(
            "harness.runner.lowercase",
            side_effect=lambda columns, rows: [
                {**row, **{col: row[col].lower() for col in columns}}
                for row in rows
            ]
        ), patch(
            "harness.runner.cast_number",
            side_effect=lambda column, rows: [
                {**row, column: float(row[column].replace(",", ""))}
                for row in rows
            ]
        ):
            output_path = run_harness(
                self.input_csv,
                "post_check_replanning_test",
                improved_mode=True,
                case={}
            )

        self.assertTrue(os.path.exists(output_path))

        self.assertEqual(
            self.read_output(output_path),
            [
                {"name": "alice", "age": "30.0"},
                {"name": "bob", "age": "40.0"}
            ]
        )

        # Improved mode must call the planner twice.
        self.assertEqual(planner_mock.call_count, 2)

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
                {**row, col: row[col].strip() for col in columns}
                for row in rows
            ]
        ), patch(
            "harness.runner.lowercase",
            side_effect=lambda columns, rows: [
                {**row, **{col: row[col].lower() for col in columns}}
                for row in rows
            ]
        ), patch(
            "harness.runner.cast_number",
            side_effect=lambda column, rows: [
                {**row, column: float(row[column].replace(",", ""))}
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


if __name__ == "__main__":
    unittest.main()
