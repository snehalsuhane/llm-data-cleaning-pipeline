import csv
import hashlib
import re
import json

def sha256_file(path):
    """Calculate the SHA-256 hash of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()

def score_cells(output_csv, gold_csv, key_columns):
    """Score the output CSV against the gold CSV based on key columns."""
    def parse_value(value):
        """Parse a value as a number if possible, otherwise return the value."""
        if re.fullmatch(r"-?\d+(\.\d+)?", value):
            return float(value)
        return value

    def read_csv_to_dict(csv_file, key_columns):
        """Read a CSV file and convert it to a dictionary indexed by key columns."""
        with open(csv_file, mode="r", newline="", encoding="utf-8-sig") as csvfile:
            reader = csv.DictReader(csvfile)
            result = {}
            for row in reader:
                key = tuple(row[col] for col in key_columns)
                if key not in result:
                    result[key] = []
                result[key].append(row)
            return result

    output_dict = read_csv_to_dict(output_csv, key_columns)
    gold_dict = read_csv_to_dict(gold_csv, key_columns)

    correct_cells = 0
    gold_cells = 0
    missing_rows = 0
    extra_rows = 0

    # Count extra rows
    for key, output_rows in output_dict.items():
        if key not in gold_dict:
            extra_rows += len(output_rows)
        else:
            extra_rows += len(output_rows) - 1

    for key, gold_rows in gold_dict.items():
        output_rows = output_dict.get(key, [])
        if output_rows:
            output_row = output_rows[0]
            for col in gold_rows[0]:
                gold_value = parse_value(gold_rows[0][col])
                output_value = parse_value(output_row.get(col, ""))
                if gold_value == output_value:
                    correct_cells += 1
                gold_cells += 1
        else:
            missing_rows += 1
            gold_cells += len(gold_rows[0])

    cell_accuracy = correct_cells / gold_cells if gold_cells > 0 else 0

    return {
        "cell_accuracy": cell_accuracy,
        "correct_cells": correct_cells,
        "gold_cells": gold_cells,
        "missing_rows": missing_rows,
        "extra_rows": extra_rows
    }

def trace_metrics(trace_path):
    """Read the JSONL trace and return metrics."""
    planning_calls = 0
    replan_calls = 0
    invalid_ops = 0
    final_plan_length = 0
    post_check_ok = None
    final_response_id = None

    with open(trace_path, "r", encoding="utf-8") as trace_file:
        for line in trace_file:
            line = line.strip()
            if not line:
                continue
            event = json.loads(line)
            if event["event"] == "planning":
                planning_calls += 1
            elif event["event"] == "replan":
                replan_calls += 1
            elif event["event"] == "validation":
                rejected = event.get("result", {}).get("rejected", [])
                invalid_ops += sum(1 for entry in rejected if entry["index"] is not None)
            elif event["event"] == "revalidation":
                rejected = event.get("result", {}).get("rejected", [])
                invalid_ops += sum(1 for entry in rejected if entry["index"] is not None)
            elif event["event"] == "completed":
                final_response_id = event["response_id"]

        trace_file.seek(0)  # Reset file pointer to the beginning of the file

        for line in trace_file:
            line = line.strip()
            if not line:
                continue
            event = json.loads(line)
            if event["event"] == "execution" and event["response_id"] == final_response_id:
                final_plan_length += 1
            elif event["event"] == "post_check" and event["response_id"] == final_response_id:
                post_check_ok = event.get("result", {}).get("ok")

    return {
        "planning_calls": planning_calls,
        "replan_calls": replan_calls,
        "invalid_ops": invalid_ops,
        "final_plan_length": final_plan_length,
        "post_check_ok": post_check_ok
    }

def score_case(case_path, output_csv, trace_path):
    """Score a case based on the output CSV, trace path, and case JSON."""
    with open(case_path, "r", encoding="utf-8") as case_file:
        case_data = json.load(case_file)

    case_id = case_data["case_id"]
    key_columns = case_data["post_checks"]["key_columns"]
    gold_csv = f"data/gold/{case_id}.csv"

    scoring_results = score_cells(output_csv, gold_csv, key_columns)
    trace_results = trace_metrics(trace_path)
    reference_plan_length = len(case_data.get("reference_cleaning_plan", []))
    output_sha256 = sha256_file(output_csv)

    return {
        "case_id": case_id,
        **scoring_results,
        **trace_results,
        "reference_plan_length": reference_plan_length,
        "output_sha256": output_sha256
    }
