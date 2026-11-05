import os
import json

def check_case(case_data, filename):
    required_keys = {"case_id", "description", "input_data", "expected_faults", "reference_cleaning_plan", "expected_gold_output"}
    problems = []

    # Check for required keys
    missing_keys = required_keys - set(case_data.keys())
    if missing_keys:
        problems.append(f"Missing keys: {', '.join(missing_keys)}")

    # Check input_data
    if "input_data" in case_data:
        input_data = case_data["input_data"]
        if "columns" not in input_data or "rows" not in input_data:
            problems.append("input_data must contain 'columns' and 'rows'")
        else:
            columns = input_data["columns"]
            for i, row in enumerate(input_data["rows"]):
                if len(row) != len(columns):
                    problems.append(f"Row {i} in input_data has {len(row)} values but {len(columns)} columns are defined")
                for cell in row:
                    if not isinstance(cell, str):
                        problems.append(f"Cell in Row {i} of input_data is not a string")

    # Check reference_cleaning_plan
    if "reference_cleaning_plan" in case_data:
        valid_operations = {"trim", "lowercase", "normalise_dates", "map_values", "fill_missing", "cast_number", "drop_empty_rows", "dedupe"}
        for step in case_data["reference_cleaning_plan"]:
            if "operation" not in step:
                problems.append("Each step in reference_cleaning_plan must have an 'operation'")
            elif step["operation"] not in valid_operations:
                problems.append(f"Invalid operation '{step['operation']}' in reference_cleaning_plan")
            else:
                if step["operation"] in {"trim", "lowercase"}:
                    if "columns" not in step:
                        problems.append(f"Step with operation '{step['operation']}' must have 'columns': {step}")
                    elif not isinstance(step["columns"], list):
                        problems.append(f"'columns' in step with operation '{step['operation']}' must be a list: {step}")
                elif step["operation"] in {"normalise_dates", "map_values", "fill_missing", "cast_number"}:
                    if "column" not in step:
                        problems.append(f"Step with operation '{step['operation']}' must have 'column': {step}")
                    elif not isinstance(step["column"], str):
                        problems.append(f"'column' in step with operation '{step['operation']}' must be a string: {step}")
                elif step["operation"] == "drop_empty_rows":
                    if "keys" in step:
                        problems.append(f"Step with operation 'drop_empty_rows' should not have 'keys': {step}")
                elif step["operation"] == "dedupe":
                    if "keys" not in step:
                        problems.append(f"Step with operation 'dedupe' must have 'keys': {step}")
                    elif not isinstance(step["keys"], list):
                        problems.append(f"'keys' in step with operation 'dedupe' must be a list: {step}")

    # Check expected_gold_output
    if "expected_gold_output" in case_data:
        expected_gold_output = case_data["expected_gold_output"]
        if "columns" not in expected_gold_output or "rows" not in expected_gold_output:
            problems.append("expected_gold_output must contain 'columns' and 'rows'")
        else:
            columns = expected_gold_output["columns"]
            for i, row in enumerate(expected_gold_output["rows"]):
                if len(row) != len(columns):
                    problems.append(f"Row {i} in expected_gold_output has {len(row)} values but {len(columns)} columns are defined")

    if problems:
        return f"{filename}: {'; '.join(problems)}"
    else:
        return f"{filename}: OK"

def main():
    cases_dir = "eval/cases/"
    all_ok = True

    for filename in sorted(os.listdir(cases_dir)):
        if filename.endswith(".json"):
            filepath = os.path.join(cases_dir, filename)
            with open(filepath, 'r') as file:
                try:
                    case_data = json.load(file)
                    result = check_case(case_data, filename)
                    if result != f"{filename}: OK":
                        all_ok = False
                    print(result)
                except json.JSONDecodeError as e:
                    print(f"{filename}: Invalid JSON: {e}")
                    all_ok = False

    if not all_ok:
        exit(1)

if __name__ == "__main__":
    main()
