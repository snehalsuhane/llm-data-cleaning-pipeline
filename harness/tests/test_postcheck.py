import unittest
from harness.postcheck import post_check
import csv
import os
import json

class TestPostCheck(unittest.TestCase):

    def test_clean_rows_pass(self):
        rows = [
            {"id": "1", "date": "2023-10-01", "name": "Alice"},
            {"id": "2", "date": "2023-10-02", "name": "Bob"}
        ]
        case = {
            "post_checks": {
                "key_columns": ["id"],
                "date_columns": ["date"],
                "required_columns": ["id", "date", "name"]
            }
        }
        result = post_check(rows, case)
        self.assertTrue(result["ok"])
        self.assertEqual(result["failures"], [])

    def test_duplicate_key_reported(self):
        rows = [
            {"id": "1", "date": "2023-10-01", "name": "Alice"},
            {"id": "1", "date": "2023-10-02", "name": "Bob"}
        ]
        case = {
            "post_checks": {
                "key_columns": ["id"],
                "date_columns": ["date"],
                "required_columns": ["id", "date", "name"]
            }
        }
        result = post_check(rows, case)
        self.assertFalse(result["ok"])
        self.assertEqual(result["failures"], ["Duplicate key at row 3: ('1',)"])

    def test_invalid_date_reported(self):
        rows = [
            {"id": "1", "date": "01/10/2023", "name": "Alice"},
            {"id": "2", "date": "10-01-2023", "name": "Bob"},
            {"id": "3", "date": "2023-10-03", "name": "Charlie"}
        ]
        case = {
            "post_checks": {
                "key_columns": ["id"],
                "date_columns": ["date"],
                "required_columns": ["id", "date", "name"]
            }
        }
        result = post_check(rows, case)
        self.assertFalse(result["ok"])
        self.assertEqual(result["failures"], [
            "Invalid date at row 2, column date: 01/10/2023",
            "Invalid date at row 3, column date: 10-01-2023"
        ])

    def test_missing_value_reported(self):
        rows = [
            {"id": "1", "date": "2023-10-01", "name": ""},
            {"id": "2", "date": "", "name": "Bob"},
            {"id": "3", "date": "2023-10-03", "name": "Charlie"}
        ]
        case = {
            "post_checks": {
                "key_columns": ["id"],
                "date_columns": ["date"],
                "required_columns": ["id", "date", "name"]
            }
        }
        result = post_check(rows, case)
        self.assertFalse(result["ok"])
        self.assertEqual(result["failures"], [
            "Missing value at row 2, column name",
            "Missing value at row 3, column date"
        ])

    def test_old_output_fails(self):
        case_path = "eval/cases/f12.json"
        output_path = "eval/archive/version2-before-planner-fix/results/out/f12_improved_rep1/output.csv"
        gold_path = "data/gold/f12.csv"

        with open(case_path, "r") as case_file:
            case = json.load(case_file)

        with open(output_path, "r") as output_file:
            reader = csv.DictReader(output_file)
            output_rows = list(reader)

        result = post_check(output_rows, case)
        self.assertFalse(result["ok"])
        self.assertIn("Invalid date", result["failures"][0])

    def test_gold_output_passes(self):
        case_path = "eval/cases/f12.json"
        gold_path = "data/gold/f12.csv"

        with open(case_path, "r") as case_file:
            case = json.load(case_file)

        with open(gold_path, "r") as gold_file:
            reader = csv.DictReader(gold_file)
            gold_rows = list(reader)

        result = post_check(gold_rows, case)
        self.assertTrue(result["ok"])
        self.assertEqual(result["failures"], [])

if __name__ == '__main__':
    unittest.main()
