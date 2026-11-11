import os
import json
from harness.runner import run_harness
from eval.score import score_case

CASES_DIR = "eval/cases"
DATA_DIR = "data/messy"
OUTPUT_DIR = "eval/results"
TRACE_DIR = "traces"

def run_case(case_name, mode, repetition):
    case_path = os.path.join(CASES_DIR, f"{case_name}.json")
    input_csv = os.path.join(DATA_DIR, f"{case_name}.csv")
    trace_path = os.path.join(TRACE_DIR, f"{case_name}_{mode}_rep{repetition}.jsonl")

    with open(case_path, "r") as case_file:
        case = json.load(case_file)

    output_path = run_harness(
        csv_file_path=input_csv,
        run_id=f"{case_name}_{mode}_rep{repetition}",
        case=case,
        timeout_seconds=120,
        improved_mode=(mode == "improved"),
    )

    if output_path is None:
        return {"status": "failed"}

    score = score_case(
        case_path=case_path,
        output_csv=output_path,
        trace_path=trace_path,
    )

    return score

def main():
    os.makedirs(os.path.join(OUTPUT_DIR, "scores"), exist_ok=True)

    scores = {}

    repetitions = int(os.getenv("REPETITIONS", 1))

    for case_name in [f"f{i:02}" for i in range(1, 13)]:
        scores[case_name] = {
            "baseline": {},
            "improved": {},
        }
        for mode in ["baseline", "improved"]:
            for repetition in range(1, repetitions + 1):  # Use the configurable repetitions
                run_id = f"{case_name}_{mode}_rep{repetition}"
                scores[case_name][mode][run_id] = run_case(case_name, mode, repetition)

                # Save results.json after every completed evaluation
                with open(os.path.join(OUTPUT_DIR, "scores", "results.json"), "w") as scores_file:
                    json.dump(scores, scores_file, indent=4)

if __name__ == "__main__":
    main()
