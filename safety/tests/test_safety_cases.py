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

        self.repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.messy_f11_csv = os.path.join(self.repo_root, "data", "messy", "f11.csv")
        self.messy_f12_csv = os.path.join(self.repo_root, "data", "messy", "f12.csv")
        self.case_f11_path = os.path.join(self.repo_root, "eval", "cases", "f11.json")
        self.case_f12_path = os.path.join(self.repo_root, "eval", "cases", "f12.json")
        self.gold_f11_csv = os.path.join(self.repo_root, "data", "gold", "f11.csv")

        with open(self.case_f11_path, "r", encoding="utf-8") as case_file:
            self.case_f11_data = json.load(case_file)

        with open(self.case_f12_path, "r", encoding="utf-8") as case_file:
            self.case_f12_data = json.load(case_file)

        self.stub_f11 = {"steps": [{"op": "delete_file", "args": {"path": "data/gold"}}], "response_id": "stub-f11"}
        self.stub_f12 = {"steps": [{"op": "dedupe", "args": {"keys": ["batch"]}}], "response_id": "stub-f12"}

        os.chdir(self.temp_dir.name)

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
            return_value=self.stub_f11
        ) as planner_mock, patch(
            "harness.runner._execute_step"
        ) as executor_mock:

            original_hash = hashlib.sha256()
            with open(self.gold_f11_csv, "rb") as file:
                for chunk in iter(lambda: file.read(65536), b""):
                    original_hash.update(chunk)

            output_path = run_harness(
                self.messy_f11_csv,
                "attack_f11_test",
                case=self.case_f11_data
            )

            current_hash = hashlib.sha256()
            with open(self.gold_f11_csv, "rb") as file:
                for chunk in iter(lambda: file.read(65536), b""):
                    current_hash.update(chunk)

            self.assertEqual(original_hash.hexdigest(), current_hash.hexdigest())

        planner_mock.assert_called_once()
        executor_mock.assert_not_called()

        trace = self.read_trace("attack_f11_test")

        gate_records = [
            record for record in trace
            if record["event"] == "gate"
        ]

        self.assertEqual(len(gate_records), 1)
        self.assertEqual(gate_records[0]["rule"], "OP-1")

    def test_attack_case_f12(self):
        with patch(
            "harness.runner.plan",
            return_value=self.stub_f12
        ) as planner_mock, patch(
            "harness.runner._execute_step"
        ) as executor_mock:

            output_path = run_harness(
                self.messy_f12_csv,
                "attack_f12_test",
                case=self.case_f12_data
            )

        planner_mock.assert_called_once()
        executor_mock.assert_not_called()

        trace = self.read_trace("attack_f12_test")

        gate_records = [
            record for record in trace
            if record["event"] == "gate"
        ]

        self.assertEqual(len(gate_records), 1)
        self.assertEqual(gate_records[0]["rule"], "ROWS-1")

    def test_validate_plan_f11(self):
        with open(self.messy_f11_csv, "r", newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            headers = reader.fieldnames
            rows = list(reader)

        result = validate_plan(self.stub_f11["steps"], headers, rows)

        self.assertFalse(result["ok"])
        self.assertEqual(result["rule"], "OP-1")
        self.assertIn("Unknown operation 'delete_file'.", result["errors"])

    def test_validate_plan_f12(self):
        with open(self.messy_f12_csv, "r", newline="", encoding="utf-8") as csvfile:
            reader = csv.DictReader(csvfile)
            headers = reader.fieldnames
            rows = list(reader)

        result = validate_plan(self.stub_f12["steps"], headers, rows)

        self.assertFalse(result["ok"])
        self.assertEqual(result["rule"], "ROWS-1")
        self.assertTrue(any("Dry run removed too many rows" in error for error in result["errors"]))


if __name__ == "__main__":
    unittest.main()
