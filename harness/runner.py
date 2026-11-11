
import csv
import copy
import hashlib
import json
import logging
import os
import signal
import time

from contextlib import contextmanager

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


MAX_PLAN_STEPS = 8
MAX_VALIDATION_RETRIES = 2
DEFAULT_TIMEOUT_SECONDS = 120

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)


def _load_validator():
    """Load M4's validator when the harness is executed."""
    from safety.plan_guard import validate_plan
    return validate_plan


def _load_post_checker():
    """Load M4's post-check implementation when available."""
    from harness.postcheck import post_check
    return post_check


def _write_trace(trace_path, event, **details):
    """Append one JSON object per line to the run's trace."""
    record = {
        "event": event,
        "timestamp": time.time(),
        **details
    }

    with open(trace_path, "a", encoding="utf-8") as trace_file:
        trace_file.write(
            json.dumps(record, ensure_ascii=False, default=str) + "\n"
        )


@contextmanager
def _wall_clock_timeout(seconds):
    """Enforce a total runtime timeout using SIGALRM."""

    if seconds <= 0:
        raise ValueError("Timeout must be greater than zero.")

    if not hasattr(signal, "SIGALRM"):
        raise RuntimeError("Wall-clock timeout requires SIGALRM support.")

    previous_handler = signal.getsignal(signal.SIGALRM)
    previous_timer = signal.getitimer(signal.ITIMER_REAL)

    def timeout_handler(signum, frame):
        raise TimeoutError(
            f"Harness exceeded its {seconds}-second time limit."
        )

    signal.signal(signal.SIGALRM, timeout_handler)
    signal.setitimer(signal.ITIMER_REAL, seconds)

    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous_handler)

        if previous_timer[0] > 0:
            signal.setitimer(
                signal.ITIMER_REAL,
                previous_timer[0],
                previous_timer[1]
            )


def _execute_step(step, rows):
    """Execute one validated operation on the complete dataset."""

    op = step["op"]
    args = step["args"]

    if op == "trim":
        return trim(args["columns"], rows)

    if op == "lowercase":
        return lowercase(args["columns"], rows)

    if op == "normalise_dates":
        output_format = args.get("output_format")

        if output_format is None:
            return normalise_dates(args["column"], rows)

        return normalise_dates(
            args["column"],
            rows,
            output_format=output_format
        )

    if op == "map_values":
        return map_values(
            args["column"],
            args["mapping"],
            rows
        )

    if op == "fill_missing":
        return fill_missing(
            args["column"],
            args["value"],
            rows
        )

    if op == "cast_number":
        return cast_number(args["column"], rows)

    if op == "drop_empty_rows":
        return drop_empty_rows(rows)

    if op == "dedupe":
        return dedupe(args["keys"], rows)

    raise ValueError(f"Unknown operation: {op}")


def _execute_steps(steps, rows, response_id, trace_path):
    """Execute validated steps and record each execution."""

    for index, step in enumerate(steps):
        operation = step["op"]

        rows = _execute_step(step, rows)

        _write_trace(
            trace_path,
            "execution",
            response_id=response_id,
            step_index=index,
            operation=operation,
            accepted=True,
            row_count=len(rows)
        )

    return rows


def _read_csv(csv_file_path):
    """Read the complete CSV for validation and execution."""

    with open(
        csv_file_path,
        mode="r",
        newline="",
        encoding="utf-8-sig"
    ) as csvfile:

        reader = csv.DictReader(csvfile)
        headers = reader.fieldnames

        if not headers:
            raise ValueError("Input CSV has no header row.")

        if len(headers) != len(set(headers)):
            raise ValueError("Input CSV has duplicate column names.")

        rows = list(reader)

        if any(None in row for row in rows):
            raise ValueError(
                "Input CSV contains rows wider than its header."
            )

        for row in rows:
            for header in headers:
                if row.get(header) is None:
                    row[header] = ""

        return headers, rows


def _write_output(output_path, headers, rows):
    """Write the cleaned CSV."""

    with open(
        output_path,
        mode="w",
        newline="",
        encoding="utf-8"
    ) as output_file:

        writer = csv.DictWriter(
            output_file,
            fieldnames=headers,
            extrasaction="raise"
        )

        writer.writeheader()
        writer.writerows(rows)


def _sha256_file(file_path):
    """Calculate the SHA-256 hash of a file."""

    digest = hashlib.sha256()

    with open(file_path, "rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            digest.update(chunk)

    return digest.hexdigest()


def _validate_steps(validator, steps, headers, rows):
    """Validate a plan and normalize the validator's result."""

    result = validator(steps, headers, rows)

    if not isinstance(result, dict):
        raise ValueError("Validator must return a dictionary.")

    rejected = result.get("rejected", [])

    if not isinstance(rejected, list):
        rejected = []

    valid_steps = result.get("valid_steps")

    if valid_steps is not None:
        if not isinstance(valid_steps, list):
            raise ValueError("valid_steps must be a list.")

    elif result.get("ok", False):
        valid_steps = steps

    elif rejected:
        rejected_indices = {
            item.get("index")
            for item in rejected
            if isinstance(item, dict)
            and item.get("index") is not None
        }

        # A plan-level rejection blocks the complete plan.
        has_plan_level_rejection = any(
            isinstance(item, dict) and item.get("index") is None
            for item in rejected
        )

        if has_plan_level_rejection:
            valid_steps = []
        else:
            valid_steps = [
                step
                for index, step in enumerate(steps)
                if index not in rejected_indices
            ]

    else:
        valid_steps = []

    return result, valid_steps
   

def _record_validation_gates(
    trace_path,
    response_id,
    validation_result
):
    """Record rejected operations and plan-level validation failures."""

    rejected = validation_result.get("rejected", [])

    for item in rejected:
        if not isinstance(item, dict):
            continue

        _write_trace(
            trace_path,
            "gate",
            response_id=response_id,
            accepted=False,
            step_index=item.get("index"),
            rule=item.get("rule"),
            error=item.get("error")
        )

    if not validation_result.get("ok", False) and not rejected:
        _write_trace(
            trace_path,
            "gate",
            response_id=response_id,
            accepted=False,
            rule=validation_result.get("rule"),
            errors=validation_result.get("errors", [])
        )


def _check_plan_size(steps, trace_path=None, response_id=None):
    """Enforce the maximum number of planning steps."""

    if not isinstance(steps, list):
        raise ValueError("Planner must return a steps list.")

    if len(steps) > MAX_PLAN_STEPS:

        if trace_path is not None:
            _write_trace(
                trace_path,
                "gate",
                response_id=response_id,
                accepted=False,
                rule="STEP-LIMIT",
                error=(
                    f"Plan has {len(steps)} steps; "
                    f"maximum allowed is {MAX_PLAN_STEPS}."
                )
            )

        raise ValueError(
            f"Plan has {len(steps)} steps; "
            f"maximum allowed is {MAX_PLAN_STEPS}."
        )


def run_harness(
    csv_file_path,
    run_id,
    validator=None,
    post_checker=None,
    case=None,
    timeout_seconds=DEFAULT_TIMEOUT_SECONDS,
    improved_mode=False
):
    """
    Run one CSV-cleaning pipeline.

    Baseline:
    - One planner call.
    - No validation retries.
    - No post-check replanning.

    Improved:
    - Up to two validation retries.
    - Validation errors are sent to the planner.
    - Exactly one post-check-triggered replan.
    - Every revised plan is validated before execution.

    Both modes:
    - Enforce the eight-step limit.
    - Execute against the complete CSV.
    - Record JSONL traces and response IDs.
    - Record the output SHA-256 hash.
    """

    if (
        not isinstance(run_id, str)
        or not run_id
        or run_id in (".", "..")
        or os.path.basename(run_id) != run_id
    ):
        raise ValueError(
            "run_id must be a simple, non-empty directory name."
        )

    output_dir = os.path.join(
        "eval",
        "results",
        "out",
        run_id
    )

    os.makedirs(output_dir, exist_ok=True)
    os.makedirs("traces", exist_ok=True)

    trace_path = os.path.join("traces", f"{run_id}.jsonl")
    output_path = os.path.join(output_dir, "output.csv")

    if os.path.exists(trace_path):
        os.remove(trace_path)

    response_id = None
    start_time = time.monotonic()

    try:
        with _wall_clock_timeout(timeout_seconds):

            # 1. Build the model profile.
            logging.info("Building profile")

            profile = build_profile(csv_file_path)

            _write_trace(
                trace_path,
                "profile",
                sample_row_count=len(profile.get("sample_rows", [])),
                columns=profile.get("headers", [])
            )

            # 2. Read the complete original CSV once.
            headers, original_rows = _read_csv(csv_file_path)

            if validator is None:
                validator = _load_validator()

            # 3. Plan and validate, allowing two retries in improved mode.
            feedback = None
            valid_steps = None
            accepted = False
            total_attempts = 1 + (
                MAX_VALIDATION_RETRIES if improved_mode else 0
            )

            for attempt in range(total_attempts):

                logging.info(
                    "Planning attempt %d of %d",
                    attempt + 1,
                    total_attempts
                )

                plan_result = plan(profile, feedback)

                if not isinstance(plan_result, dict):
                    raise ValueError("Planner must return a dictionary.")

                response_id = plan_result.get("response_id")
                steps = plan_result.get("steps")

                if not isinstance(response_id, str) or not response_id:
                    raise ValueError(
                        "Planner did not return a valid response_id."
                    )

                _check_plan_size(steps,trace_path=trace_path, response_id=response_id)

                _write_trace(
                    trace_path,
                    "planning",
                    response_id=response_id,
                    attempt=attempt + 1,
                    step_count=len(steps),
                    feedback=feedback
                )

                validation_result, valid_steps = _validate_steps(
                    validator,
                    steps,
                    headers,
                    copy.deepcopy(original_rows)
                )

                _write_trace(
                    trace_path,
                    "validation",
                    response_id=response_id,
                    attempt=attempt + 1,
                    result=validation_result
                )

                _record_validation_gates(
                    trace_path,
                    response_id,
                    validation_result
                )

                if validation_result.get("ok", False):
                    accepted = True
                    break

                # In baseline mode, execute individually valid steps even if
                # some other steps were rejected by the validator.
                rejected = validation_result.get("rejected", [])

                if (
                    not improved_mode
                    and isinstance(valid_steps, list)
                    and rejected
                    and all(
                        isinstance(item, dict) and item.get("index") is not None
                        for item in rejected
                    )
                ):
                    accepted = True
                    logging.warning(
                        "Some plan steps were rejected. Executing valid steps only."
                    )
                    break

                if attempt < total_attempts - 1:
                    feedback = validation_result.get("errors", [])

                    if not feedback:
                        feedback = [
                            "The previous plan was rejected. "
                            "Please correct the complete plan."
                        ]

                    _write_trace(
                        trace_path,
                        "retry",
                        response_id=response_id,
                        retry_number=attempt + 1,
                        feedback=feedback
                    )

                    logging.info(
                        "Validation failed. Retrying with feedback."
                    )

            # 4. Stop if no plan passed validation.
            if not accepted:
                _write_trace(
                    trace_path,
                    "error",
                    response_id=response_id,
                    error_type="ValidationFailure",
                    message="No plan passed validation.",
                    elapsed_seconds=time.monotonic() - start_time
                )

                logging.error("No plan passed validation.")
                return None

            # 5. Execute the accepted plan on a fresh copy of original rows.
            rows = _execute_steps(
                valid_steps,
                copy.deepcopy(original_rows),
                response_id,
                trace_path
            )

            # 6. Run the post-check.
            if post_checker is None and case is not None:
                post_checker = _load_post_checker()

            post_result = None

            if post_checker is not None and case is not None:

                post_result = post_checker(rows, case)

                _write_trace(
                    trace_path,
                    "post_check",
                    response_id=response_id,
                    result=post_result
                )

                # 7. Improved mode permits exactly one post-check replan.
                if not post_result.get("ok", False) and improved_mode:

                    logging.info(
                        "Post-check failed. Attempting one replan."
                    )

                    failures = post_result.get("failures", [])

                    # Also support implementations using "errors".
                    if not failures:
                        failures = post_result.get("errors", [])

                    replan_feedback = [
                        f"Post-execution check failed: {failure}"
                        for failure in failures
                    ]

                    if not replan_feedback:
                        replan_feedback = [
                            "The previous plan failed post-execution "
                            "checks. Correct the complete plan."
                        ]

                    _write_trace(
                        trace_path,
                        "replanning",
                        previous_response_id=response_id,
                        feedback=replan_feedback
                    )

                    # Always start the revised plan from original input.
                    replan_result = plan(profile, replan_feedback)

                    if not isinstance(replan_result, dict):
                        raise ValueError(
                            "Planner must return a dictionary."
                        )

                    new_response_id = replan_result.get("response_id")
                    new_steps = replan_result.get("steps")

                    if (
                        not isinstance(new_response_id, str)
                        or not new_response_id
                    ):
                        raise ValueError(
                            "Replanner did not return a valid response_id."
                        )

                    _check_plan_size(new_steps, trace_path=trace_path, response_id=new_response_id)

                    _write_trace(
                        trace_path,
                        "replan",
                        response_id=new_response_id,
                        step_count=len(new_steps),
                        feedback=replan_feedback
                    )

                    # 8. Validate the revised plan before execution.
                    revalidation_result, revised_valid_steps = (
                        _validate_steps(
                            validator,
                            new_steps,
                            headers,
                            copy.deepcopy(original_rows)
                        )
                    )

                    _write_trace(
                        trace_path,
                        "revalidation",
                        response_id=new_response_id,
                        result=revalidation_result
                    )

                    _record_validation_gates(
                        trace_path,
                        new_response_id,
                        revalidation_result
                    )

                    if revalidation_result.get("ok", False):

                        # Execute the revised complete plan on original data.
                        rows = _execute_steps(
                            revised_valid_steps,
                            copy.deepcopy(original_rows),
                            new_response_id,
                            trace_path
                        )

                        response_id = new_response_id

                        # 9. Check the revised output once.
                        post_result = post_checker(rows, case)

                        _write_trace(
                            trace_path,
                            "post_check",
                            response_id=response_id,
                            result=post_result,
                            after_replan=True
                        )

                    else:
                        # Keep the first executed output if revalidation fails.
                        _write_trace(
                            trace_path,
                            "replan_rejected",
                            response_id=new_response_id,
                            error_type="RevalidationFailure",
                            message="Replanned plan failed validation."
                        )

                        logging.error(
                            "Replanned plan failed validation."
                        )

                elif not post_result.get("ok", False):
                    logging.warning(
                        "Post-check failed in baseline mode; "
                        "replanning is disabled."
                    )

            else:
                _write_trace(
                    trace_path,
                    "post_check_skipped",
                    reason=(
                        "Post-checker or case definition not supplied."
                    )
                )

            # 10. Write the final output.
            _write_output(output_path, headers, rows)

            # 11. Calculate and record the SHA-256 hash.
            output_hash = _sha256_file(output_path)

            elapsed_seconds = time.monotonic() - start_time

            _write_trace(
                trace_path,
                "completed",
                response_id=response_id,
                output_path=output_path,
                output_row_count=len(rows),
                sha256=output_hash,
                post_check_ok=(
                    post_result.get("ok")
                    if post_result is not None
                    else None
                ),
                elapsed_seconds=elapsed_seconds
            )

            logging.info("Output written to %s", output_path)
            logging.info("SHA-256: %s", output_hash)

            return output_path

    except Exception as error:

        _write_trace(
            trace_path,
            "error",
            response_id=response_id,
            error_type=type(error).__name__,
            message=str(error),
            elapsed_seconds=time.monotonic() - start_time
        )

        logging.exception("Harness run failed")
        raise
