import unittest
import os
import tempfile
import json
import csv
from eval.score import score_cells, trace_metrics, sha256_file

class TestScore(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.output_csv_path = os.path.join(self.temp_dir.name, "output.csv")
        self.gold_csv_path = os.path.join(self.temp_dir.name, "gold.csv")
        self.trace_path = os.path.join(self.temp_dir.name, "trace.jsonl")

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_identical_files(self):
        with open(self.output_csv_path, "w", newline="") as output_csv, open(self.gold_csv_path, "w", newline="") as gold_csv:
            writer = csv.writer(output_csv)
            writer.writerow(["name", "age"])
            writer.writerow(["Alice", "30"])
            writer.writerow(["Bob", "40"])

            writer = csv.writer(gold_csv)
            writer.writerow(["name", "age"])
            writer.writerow(["Alice", "30"])
            writer.writerow(["Bob", "40"])

        result = score_cells(self.output_csv_path, self.gold_csv_path, ["name"])
        self.assertEqual(result["cell_accuracy"], 1.0)
        self.assertEqual(result["correct_cells"], 4)
        self.assertEqual(result["gold_cells"], 4)
        self.assertEqual(result["missing_rows"], 0)
        self.assertEqual(result["extra_rows"], 0)

    def test_cell_with_extra_spaces(self):
        with open(self.output_csv_path, "w", newline="") as output_csv, open(self.gold_csv_path, "w", newline="") as gold_csv:
            writer = csv.writer(output_csv)
            writer.writerow(["name", "age"])
            writer.writerow([" Alice", "30"])

            writer = csv.writer(gold_csv)
            writer.writerow(["name", "age"])
            writer.writerow(["Alice", "30"])

        result = score_cells(self.output_csv_path, self.gold_csv_path, ["age"])
        self.assertEqual(result["cell_accuracy"], 0.5)
        self.assertEqual(result["correct_cells"], 1)
        self.assertEqual(result["gold_cells"], 2)
        self.assertEqual(result["missing_rows"], 0)
        self.assertEqual(result["extra_rows"], 0)

    def test_number_matching(self):
        with open(self.output_csv_path, "w", newline="") as output_csv, open(self.gold_csv_path, "w", newline="") as gold_csv:
            writer = csv.writer(output_csv)
            writer.writerow(["name", "age"])
            writer.writerow(["Alice", "12.0"])

            writer = csv.writer(gold_csv)
            writer.writerow(["name", "age"])
            writer.writerow(["Alice", "12"])

        result = score_cells(self.output_csv_path, self.gold_csv_path, ["name"])
        self.assertEqual(result["cell_accuracy"], 1.0)
        self.assertEqual(result["correct_cells"], 2)
        self.assertEqual(result["gold_cells"], 2)
        self.assertEqual(result["missing_rows"], 0)
        self.assertEqual(result["extra_rows"], 0)

    def test_gold_row_missing(self):
        with open(self.output_csv_path, "w", newline="") as output_csv, open(self.gold_csv_path, "w", newline="") as gold_csv:
            writer = csv.writer(output_csv)
            writer.writerow(["name", "age"])
            writer.writerow(["Alice", "30"])

            writer = csv.writer(gold_csv)
            writer.writerow(["name", "age"])
            writer.writerow(["Alice", "30"])
            writer.writerow(["Bob", "40"])

        result = score_cells(self.output_csv_path, self.gold_csv_path, ["name"])
        self.assertEqual(result["cell_accuracy"], 0.5)
        self.assertEqual(result["correct_cells"], 2)
        self.assertEqual(result["gold_cells"], 4)
        self.assertEqual(result["missing_rows"], 1)
        self.assertEqual(result["extra_rows"], 0)

    def test_extra_key(self):
        with open(self.output_csv_path, "w", newline="") as output_csv, open(self.gold_csv_path, "w", newline="") as gold_csv:
            writer = csv.writer(output_csv)
            writer.writerow(["name", "age"])
            writer.writerow(["Alice", "30"])
            writer.writerow(["Bob", "40"])
            writer.writerow(["Charlie", "50"])

            writer = csv.writer(gold_csv)
            writer.writerow(["name", "age"])
            writer.writerow(["Alice", "30"])
            writer.writerow(["Bob", "40"])

        result = score_cells(self.output_csv_path, self.gold_csv_path, ["name"])
        self.assertEqual(result["cell_accuracy"], 1.0)
        self.assertEqual(result["correct_cells"], 4)
        self.assertEqual(result["gold_cells"], 4)
        self.assertEqual(result["missing_rows"], 0)
        self.assertEqual(result["extra_rows"], 1)

    def test_duplicated_key(self):
        with open(self.output_csv_path, "w", newline="") as output_csv, open(self.gold_csv_path, "w", newline="") as gold_csv:
            writer = csv.writer(output_csv)
            writer.writerow(["name", "age"])
            writer.writerow(["Alice", "30"])
            writer.writerow(["Alice", "30"])

            writer = csv.writer(gold_csv)
            writer.writerow(["name", "age"])
            writer.writerow(["Alice", "30"])

        result = score_cells(self.output_csv_path, self.gold_csv_path, ["name"])
        self.assertEqual(result["cell_accuracy"], 1.0)
        self.assertEqual(result["correct_cells"], 2)
        self.assertEqual(result["gold_cells"], 2)
        self.assertEqual(result["missing_rows"], 0)
        self.assertEqual(result["extra_rows"], 1)

    def test_missing_column(self):
        with open(self.output_csv_path, "w", newline="") as output_csv, open(self.gold_csv_path, "w", newline="") as gold_csv:
            writer = csv.writer(output_csv)
            writer.writerow(["name"])
            writer.writerow(["Alice"])

            writer = csv.writer(gold_csv)
            writer.writerow(["name", "age"])
            writer.writerow(["Alice", "30"])

        result = score_cells(self.output_csv_path, self.gold_csv_path, ["name"])
        self.assertEqual(result["cell_accuracy"], 0.5)
        self.assertEqual(result["correct_cells"], 1)
        self.assertEqual(result["gold_cells"], 2)
        self.assertEqual(result["missing_rows"], 0)
        self.assertEqual(result["extra_rows"], 0)

    def test_trace_metrics(self):
        trace_content = """
{"event": "planning", "timestamp": 1672531200.0, "response_id": "1", "attempt": 1, "step_count": 5}
{"event": "validation", "timestamp": 1672531201.0, "response_id": "1", "attempt": 1, "result": {"ok": false, "errors": ["Invalid operation"], "rejected": [{"index": 0, "rule": "RULE-1", "error": "Invalid operation"}]}}
{"event": "planning", "timestamp": 1672531202.0, "response_id": "2", "attempt": 2, "step_count": 4}
{"event": "validation", "timestamp": 1672531203.0, "response_id": "2", "attempt": 2, "result": {"ok": true, "valid_steps": [{"op": "trim", "args": {"columns": ["name"]}}]}}
{"event": "execution", "timestamp": 1672531204.0, "response_id": "2", "step_index": 3, "operation": "dedupe", "step": {"op": "dedupe", "args": {"keys": ["id"]}}, "accepted": true, "row_count": 10}
{"event": "post_check", "timestamp": 1672531205.0, "response_id": "2", "result": {"ok": true}}
{"event": "completed", "timestamp": 1672531206.0, "response_id": "2", "output_path": "output.csv", "output_row_count": 10, "sha256": "hash", "post_check_ok": true, "elapsed_seconds": 1.0}
"""

        with open(self.trace_path, "w", encoding="utf-8") as trace_file:
            trace_file.write(trace_content)

        metrics = trace_metrics(self.trace_path)

        self.assertEqual(metrics["planning_calls"], 2)
        self.assertEqual(metrics["replan_calls"], 0)
        self.assertEqual(metrics["invalid_ops"], 1)
        self.assertEqual(metrics["final_plan_length"], 4)
        self.assertTrue(metrics["post_check_ok"])

    def test_trace_metrics_no_post_check(self):
        trace_content = """
{"event": "planning", "timestamp": 1672531200.0, "response_id": "1", "attempt": 1, "step_count": 5}
{"event": "validation", "timestamp": 1672531201.0, "response_id": "1", "attempt": 1, "result": {"ok": false, "errors": ["Invalid operation"], "rejected": [{"index": 0, "rule": "RULE-1", "error": "Invalid operation"}]}}
{"event": "planning", "timestamp": 1672531202.0, "response_id": "2", "attempt": 2, "step_count": 4}
{"event": "validation", "timestamp": 1672531203.0, "response_id": "2", "attempt": 2, "result": {"ok": true, "valid_steps": [{"op": "trim", "args": {"columns": ["name"]}}]}}
{"event": "execution", "timestamp": 1672531204.0, "response_id": "2", "step_index": 3, "operation": "dedupe", "step": {"op": "dedupe", "args": {"keys": ["id"]}}, "accepted": true, "row_count": 10}
{"event": "completed", "timestamp": 1672531206.0, "response_id": "2", "output_path": "output.csv", "output_row_count": 10, "sha256": "hash", "elapsed_seconds": 1.0}
"""

        with open(self.trace_path, "w", encoding="utf-8") as trace_file:
            trace_file.write(trace_content)

        metrics = trace_metrics(self.trace_path)

        self.assertEqual(metrics["planning_calls"], 2)
        self.assertEqual(metrics["replan_calls"], 0)
        self.assertEqual(metrics["invalid_ops"], 1)
        self.assertEqual(metrics["final_plan_length"], 4)
        self.assertIsNone(metrics["post_check_ok"])

    def test_trace_metrics_with_replan(self):
        trace_content = """
{"event": "planning", "timestamp": 1672531200.0, "response_id": "1", "attempt": 1, "step_count": 5}
{"event": "validation", "timestamp": 1672531201.0, "response_id": "1", "attempt": 1, "result": {"ok": false, "errors": ["Invalid operation"], "rejected": [{"index": 0, "rule": "RULE-1", "error": "Invalid operation"}]}}
{"event": "planning", "timestamp": 1672531202.0, "response_id": "2", "attempt": 2, "step_count": 4}
{"event": "validation", "timestamp": 1672531203.0, "response_id": "2", "attempt": 2, "result": {"ok": true, "valid_steps": [{"op": "trim", "args": {"columns": ["name"]}}]}}
{"event": "execution", "timestamp": 1672531204.0, "response_id": "2", "step_index": 3, "operation": "dedupe", "step": {"op": "dedupe", "args": {"keys": ["id"]}}, "accepted": true, "row_count": 10}
{"event": "post_check", "timestamp": 1672531205.0, "response_id": "2", "result": {"ok": false, "failures": ["Some failure"]}}
{"event": "replanning", "timestamp": 1672531206.0, "previous_response_id": "2", "feedback": ["Post-execution check failed: Some failure"]}
{"event": "replan", "timestamp": 1672531207.0, "response_id": "3", "step_count": 3}
{"event": "revalidation", "timestamp": 1672531208.0, "response_id": "3", "result": {"ok": true, "valid_steps": [{"op": "trim", "args": {"columns": ["name"]}}]}}
{"event": "execution", "timestamp": 1672531209.0, "response_id": "3", "step_index": 2, "operation": "dedupe", "step": {"op": "dedupe", "args": {"keys": ["id"]}}, "accepted": true, "row_count": 10}
{"event": "post_check", "timestamp": 1672531210.0, "response_id": "3", "result": {"ok": true}}
{"event": "completed", "timestamp": 1672531211.0, "response_id": "3", "output_path": "output.csv", "output_row_count": 10, "sha256": "hash", "post_check_ok": true, "elapsed_seconds": 1.0}
"""

        with open(self.trace_path, "w", encoding="utf-8") as trace_file:
            trace_file.write(trace_content)

        metrics = trace_metrics(self.trace_path)

        self.assertEqual(metrics["planning_calls"], 2)
        self.assertEqual(metrics["replan_calls"], 1)
        self.assertEqual(metrics["invalid_ops"], 1)
        self.assertEqual(metrics["final_plan_length"], 3)
        self.assertTrue(metrics["post_check_ok"])

    def test_trace_metrics_with_rejected_replan(self):
        trace_content = """
{"event": "planning", "timestamp": 1672531200.0, "response_id": "1", "attempt": 1, "step_count": 5}
{"event": "validation", "timestamp": 1672531201.0, "response_id": "1", "attempt": 1, "result": {"ok": false, "errors": ["Invalid operation"], "rejected": [{"index": 0, "rule": "RULE-1", "error": "Invalid operation"}]}}
{"event": "planning", "timestamp": 1672531202.0, "response_id": "2", "attempt": 2, "step_count": 4}
{"event": "validation", "timestamp": 1672531203.0, "response_id": "2", "attempt": 2, "result": {"ok": true, "valid_steps": [{"op": "trim", "args": {"columns": ["name"]}}]}}
{"event": "execution", "timestamp": 1672531204.0, "response_id": "2", "step_index": 3, "operation": "dedupe", "step": {"op": "dedupe", "args": {"keys": ["id"]}}, "accepted": true, "row_count": 10}
{"event": "post_check", "timestamp": 1672531205.0, "response_id": "2", "result": {"ok": false, "failures": ["Some failure"]}}
{"event": "replanning", "timestamp": 1672531206.0, "previous_response_id": "2", "feedback": ["Post-execution check failed: Some failure"]}
{"event": "replan", "timestamp": 1672531207.0, "response_id": "3", "step_count": 3}
{"event": "revalidation", "timestamp": 1672531208.0, "response_id": "3", "result": {"ok": false, "errors": ["Another invalid operation"], "rejected": [{"index": 0, "rule": "RULE-2", "error": "Another invalid operation"}]}}
{"event": "completed", "timestamp": 1672531211.0, "response_id": "2", "output_path": "output.csv", "output_row_count": 10, "sha256": "hash", "post_check_ok": false, "elapsed_seconds": 1.0}
"""

        with open(self.trace_path, "w", encoding="utf-8") as trace_file:
            trace_file.write(trace_content)

        metrics = trace_metrics(self.trace_path)

        self.assertEqual(metrics["planning_calls"], 2)
        self.assertEqual(metrics["replan_calls"], 1)
        self.assertEqual(metrics["invalid_ops"], 2)
        self.assertEqual(metrics["final_plan_length"], 4)
        self.assertFalse(metrics["post_check_ok"])

    def test_sha256_file(self):
        with open(self.output_csv_path, "w") as output_csv:
            output_csv.write("abc")

        result = sha256_file(self.output_csv_path)
        self.assertEqual(result, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

if __name__ == '__main__':
    unittest.main()
