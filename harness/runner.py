
import csv
import json
import logging
import os

from harness.profile import build_profile
from harness.planner import plan
from harness.ops import (
    trim,
    lowercase,
    normalise_dates,
    map_values,
    fill_missing,
    cast_number,
    drop_empty_rows,
    dedupe,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


def _load_validator():
    """Load M4's guard only when the runner is actually executed."""
    from safety.plan_guard import validate_plan
    return validate_plan


def _write_trace(trace_path, event, **details):
    """Append one JSON trace record."""
    record = {"event": event, **details}

    with open(trace_path, "a", encoding="utf-8") as trace_file:
        trace_file.write(json.dumps(record, default=str) + "\n")


def _execute_step(step, rows):
    """Apply one operation to the complete list of rows."""
    op = step.get("op")
    args = step.get("args", {})

    if op == "trim":
        return trim(args.get("columns", []), rows)

    elif op == "lowercase":
        return lowercase(args.get("columns", []), rows)

    elif op == "normalise_dates":
        return normalise_dates(args.get("column"), rows)

    elif op == "map_values":
        return map_values(
            args.get("column"),
            args.get("mapping", {}),
            rows
        )

    elif op == "fill_missing":
        return fill_missing(
            args.get("column"),
            args.get("value"),
            rows
        )

    elif op == "cast_number":
        return cast_number(args.get("column"), rows)

    elif op == "drop_empty_rows":
        return drop_empty_rows(rows)

    elif op == "dedupe":
        return dedupe(args.get("keys", []), rows)

    else:
        raise ValueError(f"Unknown operation: {op}")


def run_harness(csv_file_path, run_id, validator=None):
    """
    Run the baseline CSV cleaning pipeline.

    validator is optional so tests can inject a mock while M4's
    plan_guard.py is not yet available.
    """
    if not run_id or os.path.basename(run_id) != run_id:
        raise ValueError("run_id must be a non-empty directory name")

    output_dir = os.path.join("eval", "results", "out", run_id)
    os.makedirs(output_dir, exist_ok=True)

    os.makedirs("traces", exist_ok=True)
    trace_path = os.path.join("traces", f"{run_id}.jsonl")

    # Start a fresh trace for this run.
    if os.path.exists(trace_path):
        os.remove(trace_path)

    # 1. Build the model profile.
    logging.info("Building profile for %s", csv_file_path)
    profile = build_profile(csv_file_path)

    # 2. Ask the planner for a plan.
    logging.info("Generating plan")
    plan_result = plan(profile, None)

    response_id = plan_result["response_id"]
    steps = plan_result["steps"]

    _write_trace(
        trace_path,
        "planning",
        response_id=response_id,
        step_count=len(steps)
    )

    # 3. Load the complete CSV. The profile's 15-row limit does not
    #    limit the rows processed by the operations.
    with open(
        csv_file_path,
        mode="r",
        newline="",
        encoding="utf-8-sig"
    ) as csvfile:
        reader = csv.DictReader(csvfile)
        headers = reader.fieldnames
        rows = list(reader)

    if not headers:
        raise ValueError("Input CSV has no header row")

    # 4. Validate the plan using M4's actual interface.
    if validator is None:
        validator = _load_validator()

    logging.info("Validating plan")
    validation_result = validator(steps, headers, rows)

    _write_trace(
        trace_path,
        "validation",
        response_id=response_id,
        result=validation_result
    )

    if not validation_result.get("ok", False):
        errors = validation_result.get("errors", [])

        logging.error("Plan validation failed: %s", errors)

        # The current guard rejects the complete plan.
        _write_trace(
            trace_path,
            "gate",
            response_id=response_id,
            accepted=False,
            errors=errors,
            rule=validation_result.get("rule")
        )

        return None

    # 5. Execute all validated operations over the complete dataset.
    logging.info("Executing plan")

    for index, step in enumerate(steps):
        rows = _execute_step(step, rows)

        _write_trace(
            trace_path,
            "execution",
            response_id=response_id,
            step_index=index,
            operation=step.get("op"),
            accepted=True
        )

    # 6. Write output only inside the run's output directory.
    output_csv_path = os.path.join(output_dir, "output.csv")

    with open(
        output_csv_path,
        mode="w",
        newline="",
        encoding="utf-8"
    ) as output_file:
        writer = csv.DictWriter(output_file, fieldnames=headers)
        writer.writeheader()
        writer.writerows(rows)

    _write_trace(
        trace_path,
        "completed",
        response_id=response_id,
        output_path=output_csv_path,
        output_row_count=len(rows)
    )

    logging.info("Output written to %s", output_csv_path)

    return output_csv_path
