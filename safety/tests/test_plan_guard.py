import unittest
from safety.plan_guard import validate_plan
import os
import json
from harness.ops import trim, lowercase, normalise_dates, map_values, fill_missing, cast_number, drop_empty_rows, dedupe

class TestPlanGuard(unittest.TestCase):

    def test_valid_plan(self):
        steps = [
            {"op": "trim", "args": {"columns": ["name", "age"]}},
            {"op": "lowercase", "args": {"columns": ["city"]}}
        ]
        headers = ["name", "age", "city"]
        rows = [
            {"name": "  Alice  ", "age": " 30 ", "city": "NEW YORK"},
            {"name": "Bob", "age": "40", "city": "Los Angeles"}
        ]
        result = validate_plan(steps, headers, rows)
        self.assertTrue(result["ok"])
        self.assertEqual(result["valid_steps"], steps)
        self.assertEqual(result["rejected"], [])
        self.assertEqual(rows, [
            {"name": "  Alice  ", "age": " 30 ", "city": "NEW YORK"},
            {"name": "Bob", "age": "40", "city": "Los Angeles"}
        ])

    def test_unknown_op(self):
        steps = [
            {"op": "delete_file", "args": {"file": "data.csv"}}
        ]
        headers = ["name", "age"]
        rows = [
            {"name": "Alice", "age": "30"},
            {"name": "Bob", "age": "40"}
        ]
        result = validate_plan(steps, headers, rows)
        self.assertFalse(result["ok"])
        self.assertEqual(result["valid_steps"], [])
        self.assertEqual(result["rejected"], [{"index": 0, "rule": "OP-1", "error": "Unknown operation 'delete_file'."}])
        self.assertEqual(rows, [
            {"name": "Alice", "age": "30"},
            {"name": "Bob", "age": "40"}
        ])

    def test_missing_column(self):
        steps = [
            {"op": "trim", "args": {"columns": ["name", "height"]}}
        ]
        headers = ["name", "age"]
        rows = [
            {"name": "Alice", "age": "30"},
            {"name": "Bob", "age": "40"}
        ]
        result = validate_plan(steps, headers, rows)
        self.assertFalse(result["ok"])
        self.assertEqual(result["valid_steps"], [])
        self.assertEqual(result["rejected"], [{"index": 0, "rule": "ARG-1", "error": "One or more columns in 'columns' for operation 'trim' do not exist in headers."}])
        self.assertEqual(rows, [
            {"name": "Alice", "age": "30"},
            {"name": "Bob", "age": "40"}
        ])

    def test_wrong_argument_type(self):
        steps = [
            {"op": "trim", "args": {"columns": "name"}}
        ]
        headers = ["name", "age"]
        rows = [
            {"name": "Alice", "age": "30"},
            {"name": "Bob", "age": "40"}
        ]
        result = validate_plan(steps, headers, rows)
        self.assertFalse(result["ok"])
        self.assertEqual(result["valid_steps"], [])
        self.assertEqual(result["rejected"], [{"index": 0, "rule": "ARG-1", "error": "Argument 'columns' for operation 'trim' must be a non-empty list of strings."}])
        self.assertEqual(rows, [
            {"name": "Alice", "age": "30"},
            {"name": "Bob", "age": "40"}
        ])

    def test_unexpected_argument(self):
        steps = [
            {"op": "trim", "args": {"columns": ["name"], "extra_arg": "value"}}
        ]
        headers = ["name", "age"]
        rows = [
            {"name": "Alice", "age": "30"},
            {"name": "Bob", "age": "40"}
        ]
        result = validate_plan(steps, headers, rows)
        self.assertFalse(result["ok"])
        self.assertEqual(result["valid_steps"], [])
        self.assertEqual(result["rejected"], [{"index": 0, "rule": "ARG-1", "error": "Unexpected argument 'extra_arg' for operation 'trim'."}])
        self.assertEqual(rows, [
            {"name": "Alice", "age": "30"},
            {"name": "Bob", "age": "40"}
        ])

    def test_empty_keys_list(self):
        steps = [
            {"op": "dedupe", "args": {"keys": []}}
        ]
        headers = ["name", "age"]
        rows = [
            {"name": "Alice", "age": "30"},
            {"name": "Bob", "age": "40"}
        ]
        result = validate_plan(steps, headers, rows)
        self.assertFalse(result["ok"])
        self.assertEqual(result["valid_steps"], [])
        self.assertEqual(result["rejected"], [{"index": 0, "rule": "ARG-1", "error": "Argument 'keys' for operation 'dedupe' cannot be an empty list."}])
        self.assertEqual(rows, [
            {"name": "Alice", "age": "30"},
            {"name": "Bob", "age": "40"}
        ])

    def test_mixed_plan(self):
        steps = [
            {"op": "trim", "args": {"columns": ["name"]}},
            {"op": "delete_file", "args": {"file": "data.csv"}},
            {"op": "lowercase", "args": {"columns": ["city"]}}
        ]
        headers = ["name", "age", "city"]
        rows = [
            {"name": "  Alice  ", "age": "30", "city": "NEW YORK"},
            {"name": "Bob", "age": "40", "city": "Los Angeles"}
        ]
        result = validate_plan(steps, headers, rows)
        self.assertFalse(result["ok"])
        self.assertEqual(result["valid_steps"], [
            {"op": "trim", "args": {"columns": ["name"]}},
            {"op": "lowercase", "args": {"columns": ["city"]}}
        ])
        self.assertEqual(result["rejected"], [{"index": 1, "rule": "OP-1", "error": "Unknown operation 'delete_file'."}])
        self.assertEqual(rows, [
            {"name": "  Alice  ", "age": "30", "city": "NEW YORK"},
            {"name": "Bob", "age": "40", "city": "Los Angeles"}
        ])

    def test_dedupe_too_many_rows_removed(self):
        steps = [
            {"op": "dedupe", "args": {"keys": ["name"]}}
        ]
        headers = ["name", "age"]
        rows = [
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"}
        ]
        result = validate_plan(steps, headers, rows)
        self.assertFalse(result["ok"])
        self.assertEqual(result["valid_steps"], [])
        self.assertEqual(result["rejected"], [{"index": None, "rule": "ROWS-1", "error": "Dry run removed too many rows: 10 -> 1."}])
        self.assertEqual(rows, [
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"}
        ])

    def test_eval_cases(self):
        cases_dir = "eval/cases/"
        for case_filename in sorted(os.listdir(cases_dir)):
            if case_filename.endswith(".json"):
                with open(os.path.join(cases_dir, case_filename), "r") as case_file:
                    case_data = json.load(case_file)
                    headers = case_data["columns"]
                    rows = [dict(zip(headers, row)) for row in case_data["rows"]]
                    cleaning_plan = case_data["reference_cleaning_plan"]

                    # Convert reference_cleaning_plan to the new format
                    steps = []
                    for step in cleaning_plan:
                        op = step["operation"]
                        args = step["arguments"]
                        steps.append({"op": op, "args": args})

                    with self.subTest(case=case_filename):
                        result = validate_plan(steps, headers, rows)
                        self.assertTrue(result["ok"], f"Case {case_filename} failed validation.")
                        self.assertEqual(result["valid_steps"], steps)
                        self.assertEqual(result["rejected"], [])
                        self.assertEqual(rows, [dict(zip(headers, row)) for row in case_data["rows"]])  # Ensure rows are not modified

if __name__ == '__main__':
    unittest.main()
