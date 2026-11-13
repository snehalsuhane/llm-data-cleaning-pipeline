import os
import json
import time
from datetime import datetime, timezone
from harness.runner import run_harness
from eval.score import score_case

CASES_FILE = "live/cases.json"
DATA_DIR = "data/messy"
CASES_DIR = "eval/cases"
OUTPUT_DIR = "eval/results"
TRACE_DIR = "traces"

def get_utc_time():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

def get_iso_utc_time():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def merge_traces(run_id, case_ids):
    merged_trace_path = os.path.join(TRACE_DIR, f"{run_id}.jsonl")
    with open(merged_trace_path, "w", encoding="utf-8") as merged_trace_file:
        for case_id in case_ids:
            case_trace_path = os.path.join(TRACE_DIR, f"{run_id}-{case_id}.jsonl")
            if os.path.exists(case_trace_path):
                with open(case_trace_path, "r", encoding="utf-8") as case_trace_file:
                    for line in case_trace_file:
                        line = line.strip()
                        if not line:
                            continue
                        event = json.loads(line)
                        event["case_id"] = case_id
                        merged_trace_file.write(json.dumps(event, ensure_ascii=False, default=str) + "\n")
                os.remove(case_trace_path)

def main(label="live"):
    run_id = f"{label}-{get_utc_time()}"
    print(f"Run ID: {run_id}")

    with open(CASES_FILE, "r", encoding="utf-8") as cases_file:
        case_ids = json.load(cases_file)

    start_time = get_iso_utc_time()
    total_model_calls = 0
    case_scores = {}

    for case_id in case_ids:
        case_run_id = f"{run_id}-{case_id}"
        case_path = os.path.join(CASES_DIR, f"{case_id}.json")
        input_csv = os.path.join(DATA_DIR, f"{case_id}.csv")
        trace_path = os.path.join(TRACE_DIR, f"{case_run_id}.jsonl")

        with open(case_path, "r", encoding="utf-8") as case_file:
            case = json.load(case_file)

        try:
            output_path = run_harness(
                csv_file_path=input_csv,
                run_id=case_run_id,
                case=case,
                timeout_seconds=60,
                improved_mode=True,
            )

            if output_path is None:
                case_scores[case_id] = {"status": "failed"}
                continue

            score = score_case(
                case_path=case_path,
                output_csv=output_path,
                trace_path=trace_path,
            )

            case_scores[case_id] = score

            with open(trace_path, "r", encoding="utf-8") as trace_file:
                for line in trace_file:
                    line = line.strip()
                    if not line:
                        continue
                    event = json.loads(line)
                    if event["event"] in ["planning", "replan"]:
                        total_model_calls += 1

        except Exception as e:
            case_scores[case_id] = {"status": "failed", "error": str(e)}

    end_time = get_iso_utc_time()
    merge_traces(run_id, case_ids)

    result = {
        "run_id": run_id,
        "variant": "improved",
        "start_time": start_time,
        "end_time": end_time,
        "total_model_calls": total_model_calls,
        "case_scores": case_scores
    }

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(os.path.join(OUTPUT_DIR, f"{run_id}.json"), "w", encoding="utf-8") as result_file:
        json.dump(result, result_file, indent=4)

    print(f"Total Model Calls: {total_model_calls}")
    if total_model_calls > 8:
        print("Warning: Total model calls exceed 8.")

    for case_id, score in case_scores.items():
        print(f"Case {case_id}: Cell Accuracy = {score.get('cell_accuracy', 'N/A')}, Post-check OK = {score.get('post_check_ok', 'N/A')}")

if __name__ == "__main__":
    import sys
    label = sys.argv[1] if len(sys.argv) > 1 else "live"
    main(label)
