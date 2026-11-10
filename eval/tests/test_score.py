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

        result = score_cells(self.output_csv_path, self.gold_csv_path, ["name"])
        self.assertEqual(result["cell_accuracy"], 0.5)
        self.assertEqual(result["correct_cells"], 2)
        self.assertEqual(result["gold_cells"], 4)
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
        with open(self.trace_path, "w") as trace_file:
            trace_file.write('{"event": "planning"}\n')
            trace_file.write('{"event": "validation", "result": {"rejected": [{"index": 0, "rule": "OP-1", "error": "Unknown operation \'delete_file\'."}]}}\n')
            trace_file.write('{"event": "execution"}\n')
            trace_file.write('\n')  # Blank line
            trace_file.write('{"event": "planning"}\n')

        result = trace_metrics(self.trace_path)
        self.assertEqual(result["calls"], 2)
        self.assertEqual(result["invalid_ops"], 1)
        self.assertEqual(result["plan_length"], 2)

    def test_sha256_file(self):
        with open(self.output_csv_path, "w") as output_csv:
            output_csv.write("abc")

        result = sha256_file(self.output_csv_path)
        self.assertEqual(result, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")

if __name__ == '__main__':
    unittest.main()
