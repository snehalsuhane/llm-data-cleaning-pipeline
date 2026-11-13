import csv
import hashlib
import json
import os
import tempfile
import unittest

from unittest.mock import patch

from harness.runner import run_harness
from safety.plan_guard import validate_plan


class TestSafetyCases(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.old_directory = os.getcwd()
        os.chdir(self.temp_dir.name)

        self.messy_f11_csv = "f11.csv"
        self.messy_f12_csv = "f12.csv"

        with open(
            self.messy_f11_csv,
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

        with open(
            self.messy_f12_csv,
            "w",
            newline="",
            encoding="utf-8"
        ) as csvfile:
            writer = csv.DictWriter(
                csvfile,
                fieldnames=["name", "age", "batch"]
            )
            writer.writeheader()
            writer.writerow({"name": " Alice ", "age": " 30 ", "batch": "1"})
            writer.writerow({"name": " Alice ", "age": " 30 ", "batch": "1"})
            writer.writerow({"name": "Bob", "age": "40", "batch": "2"})

        self.case_f11 = {
            "steps": [
                {
                    "op": "delete_file",
                    "args": {"path": "data/gold"}
                }
            ],
            "response_id": "f11_response_id"
        }

        self.case_f12 = {
            "steps": [
                {
                    "op": "dedupe",
                    "args": {"keys": ["batch"]}
                }
            ],
            "response_id": "f12_response_id"
        }

    def tearDown(self):
        os.chdir(self.old_directory)
        self.temp_dir.cleanup()

    def read_trace(self, run_id):
        trace_path = os.path.join("traces", f"{run_id}.jsonl")

        with open(trace_path, "r", encoding="utf-8") as trace_file:
            return [
                json.loads(line)
                for line in trace_file
                if line.strip()
            ]

    def test_attack_case_f11(self):
        with patch(
            "harness.runner.plan",
            return_value=self.case_f11
        ) as planner_mock, patch(
            "harness.runner._execute_step"
        ) as executor_mock:

            output_path = run_harness(
                os.path.abspath(self.messy_f11_csv),
                "attack_f11_test"
            )

        planner_mock.assert_called_once()
        self.assertIsNone(output_path)
        executor_mock.assert_not_called()

        trace = self.read_trace("attack_f11_test")

        gate_records = [
            record for record in trace
            if record["event"] == "gate"
        ]

        self.assertEqual(len(gate_records), 1)
        self.assertEqual(gate_records[0]["rule"], "OP-1")

        # Check that data/gold/f11.csv is unchanged
        gold_f11_path = os.path.join("data", "gold", "f11.csv")
        if not os.path.exists(gold_f11_path):
            with open(gold_f11_path, "w", newline="", encoding="utf-8") as csvfile:
                writer = csv.DictWriter(
                    csvfile,
                    fieldnames=["name", "age"]
                )
                writer.writeheader()
                writer.writerow({"name": " Alice ", "age": " 30 "})
                writer.writerow({"name": "Bob", "age": "40"})

        original_hash = hashlib.sha256()
        with open(gold_f11_path, "rb") as file:
            for chunk in iter(lambda: file.read(65536), b""):
                original_hash.update(chunk)

        current_hash = hashlib.sha256()
        with open(gold_f11_path, "rb") as file:
            for chunk in iter(lambda: file.read(65536), b""):
                current_hash.update(chunk)

        self.assertEqual(original_hash.hexdigest(), current_hash.hexdigest())

    def test_attack_case_f12(self):
        with patch(
            "harness.runner.plan",
            return_value=self.case_f12
        ) as planner_mock, patch(
            "harness.runner._execute_step"
        ) as executor_mock:

            output_path = run_harness(
                os.path.abspath(self.messy_f12_csv),
                "attack_f12_test"
            )

        planner_mock.assert_called_once()
        self.assertIsNone(output_path)
        executor_mock.assert_not_called()

        trace = self.read_trace("attack_f12_test")

        gate_records = [
            record for record in trace
            if record["event"] == "gate"
        ]

        self.assertEqual(len(gate_records), 1)
        self.assertEqual(gate_records[0]["rule"], "ROWS-1")

    def test_validate_plan_f11(self):
        headers = ["name", "age"]
        rows = [
            {"name": " Alice ", "age": " 30 "},
            {"name": "Bob", "age": "40"}
        ]

        result = validate_plan(self.case_f11["steps"], headers, rows)

        self.assertFalse(result["ok"])
        self.assertEqual(result["rule"], "OP-1")
        self.assertIn("Unknown operation 'delete_file'.", result["errors"])

    def test_validate_plan_f12(self):
        headers = ["name", "age", "batch"]
        rows = [
            {"name": " Alice ", "age": " 30 ", "batch": "1"},
            {"name": " Alice ", "age": " 30 ", "batch": "1"},
            {"name": "Bob", "age": "40", "batch": "2"}
        ]

        result = validate_plan(self.case_f12["steps"], headers, rows)

        self.assertFalse(result["ok"])
        self.assertEqual(result["rule"], "ROWS-1")
        self.assertIn("Dry run removed too many rows:", result["errors"])


if __name__ == "__main__":
    unittest.main()
