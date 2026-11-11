import os
import json
from harness.runner import run_harness
from eval.score import score_case

CASES_DIR = "eval/cases"
OUTPUT_DIR = "eval/results"
TRACE_DIR = "traces"

def run_case(case_name, mode):
    case_path = os.path.join(CASES_DIR, case_name)
    output_csv = os.path.join(OUTPUT_DIR, "out", case_name, "output.csv")
    trace_path = os.path.join(TRACE_DIR, f"{case_name}_{mode}.jsonl")

    run_harness(
        csv_file_path=os.path.join(case_path, "input.csv"),
        run_id=f"{case_name}_{mode}",
        case=os.path.join(case_path, "case.json"),
        timeout_seconds=120,
        improved_mode=(mode == "improved"),
    )

    score = score_case(
        case_path=case_path,
        output_csv=output_csv,
        trace_path=trace_path,
    )

    return score

def main():
    os.makedirs(os.path.join(OUTPUT_DIR, "scores"), exist_ok=True)

    scores = {}

    for case_name in os.listdir(CASES_DIR):
        if os.path.isdir(os.path.join(CASES_DIR, case_name)):
            scores[case_name] = {
                "baseline": run_case(case_name, "baseline"),
                "improved": run_case(case_name, "improved"),
            }

    with open(os.path.join(OUTPUT_DIR, "scores", "results.json"), "w") as scores_file:
        json.dump(scores, scores_file, indent=4)

if __name__ == "__main__":
    main()
