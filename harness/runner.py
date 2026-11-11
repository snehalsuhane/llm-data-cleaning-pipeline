import csv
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
    """Load M4's post-check implementation when it is available."""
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
    """
    Enforce a total runtime timeout.

    This implementation uses SIGALRM and therefore expects the harness
    to run on the main thread on a Unix-like system.
    """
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

        # Restore any timer that was active before this context.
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
        return normalise_dates(args["column"], rows)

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
            raise ValueError("Input CSV contains rows wider than its header.")

        # DictReader uses None for missing cells. Convert those to empty
        # strings so the operation functions receive consistent row data.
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

    Baseline behaviour:
    - Exactly one planner call.
    - No validation retries.
    - No post-check replanning.
    - Validate before execution.
    - Execute the complete CSV, not just the profile samples.
    - Save output and trace information.

    Improved mode:
    - Allows up to 2 validation retries.
    - Uses feedback to correct the plan.
    - Executes only the valid steps returned by the validator.
    - Run post-check.
    - If it fails, send the failures to plan(profile, feedback).
    - Record a replan event.
    - Validate the revised plan.
    - Execute only if valid.
    - Run post-check again.
    - Stop after this one replan.

    validator and post_checker can be injected by tests or supplied
    by the respective team modules.
    """

    if (
        not isinstance(run_id, str)
        or not run_id
        or run_id in (".", "..")
        or os.path.basename(run_id) != run_id
    ):
        raise ValueError("run_id must be a simple, non-empty directory name.")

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

    # Start a fresh trace for this run.
    if os.path.exists(trace_path):
        os.remove(trace_path)

    response_id = None
    start_time = time.monotonic()

    try:
        with _wall_clock_timeout(timeout_seconds):

            # 1. Build the compact model profile.
            logging.info("Building profile")

            profile = build_profile(csv_file_path)

            _write_trace(
                trace_path,
                "profile",
                sample_row_count=len(profile.get("sample_rows", [])),
                columns=profile.get("headers", [])
            )

            # 2. Initialize variables for planning attempts.
            steps = None
            validation_result = None
            feedback = None
            retries = 0

            # 3. Loop for planning and validation.
            while retries < 3:
                logging.info("Calling planner")

                plan_result = plan(profile, feedback)

                response_id = plan_result["response_id"]
                steps = plan_result["steps"]

                _write_trace(
                    trace_path,
                    "planning",
                    response_id=response_id,
                    step_count=len(steps)
                )

                if len(steps) > MAX_PLAN_STEPS:
                    message = (
                        f"Plan has {len(steps)} steps; "
                        f"maximum allowed is {MAX_PLAN_STEPS}."
                    )

                    _write_trace(
                        trace_path,
                        "gate",
                        response_id=response_id,
                        accepted=False,
                        rule="STEP-LIMIT",
                        errors=[message]
                    )

                    raise ValueError(message)

                # 4. Read the complete CSV.
                headers, rows = _read_csv(csv_file_path)

                # 5. Validate the plan before executing anything.
                if validator is None:
                    validator = _load_validator()

                logging.info("Validating plan")

                validation_result = validator(
                    steps,
                    headers,
                    rows
                )

                _write_trace(
                    trace_path,
                    "validation",
                    response_id=response_id,
                    result=validation_result
                )

                # 6. Check if the plan is valid.
                rejected_steps = validation_result.get("rejected", [])
                valid_steps = validation_result.get("valid_steps")

                # Support validators that return only {"ok": ...}.
                if valid_steps is None:
                    valid_steps = (
                        steps if validation_result.get("ok", False) else []
                    )

                # Record every rejected step in the gate trace.
                for rejected in rejected_steps:
                    _write_trace(
                        trace_path,
                        "gate",
                        response_id=response_id,
                        accepted=False,
                        step_index=rejected.get("index"),
                        rule=rejected.get("rule"),
                        error=rejected.get("error")
                    )

                # A plan-level rejection, such as ROWS-1, blocks all steps.
                if any(item.get("index") is None for item in rejected_steps):
                    valid_steps = []

                # 7. If the plan is valid, break out of the loop.
                if validation_result.get("ok"):
                    logging.info(
                        "Executing %d accepted steps",
                        len(valid_steps)
                    )
                    break

                # 8. If the plan is invalid and we have retries left, prepare feedback.
                if retries < 2 and improved_mode:
                    feedback = validation_result.get("errors", [])
                    retries += 1
                    logging.info("Plan is invalid, retrying with feedback.")
                else:
                    logging.info("Plan is invalid after retries, stopping.")
                    break

            # 9. If no valid steps are available, handle the failure.
            if not valid_steps:
                _write_trace(
                    trace_path,
                    "error",
                    response_id=response_id,
                    error_type="ValidationFailure",
                    message="Plan is invalid after retries.",
                    elapsed_seconds=time.monotonic() - start_time
                )

                logging.error("Plan is invalid after retries.")
                return

            # 10. Execute only the valid steps.
            for index, step in enumerate(valid_steps):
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

            # 11. Run the post-check if M4's implementation is available
            #     and a case definition has been supplied.
            if post_checker is None and case is not None:
                post_checker = _load_post_checker()

            if post_checker is not None and case is not None:
                logging.info("Running post-check")

                post_result = post_checker(rows, case)

                _write_trace(
                    trace_path,
                    "post_check",
                    response_id=response_id,
                    result=post_result
                )

                # 12. If post-check fails and we are in improved mode, replan.
                if not post_result.get("ok") and improved_mode:
                    logging.info("Post-check failed, attempting to replan.")

                    feedback = post_result.get("errors", [])
                    plan_result = plan(profile, feedback)

                    response_id = plan_result["response_id"]
                    steps = plan_result["steps"]

                    _write_trace(
                        trace_path,
                        "replanning",
                        response_id=response_id,
                        step_count=len(steps)
                    )

                    # 13. Validate the new plan.
                    validation_result = validator(
                        steps,
                        headers,
                        rows
                    )

                    _write_trace(
                        trace_path,
                        "revalidation",
                        response_id=response_id,
                        result=validation_result
                    )

                    rejected_steps = validation_result.get("rejected", [])
                    valid_steps = validation_result.get("valid_steps")

                    if valid_steps is None:
                        valid_steps = (
                            steps if validation_result.get("ok", False) else []
                        )

                    for rejected in rejected_steps:
                        _write_trace(
                            trace_path,
                            "gate",
                            response_id=response_id,
                            accepted=False,
                            step_index=rejected.get("index"),
                            rule=rejected.get("rule"),
                            error=rejected.get("error")
                        )

                    if any(item.get("index") is None for item in rejected_steps):
                        valid_steps = []

                    # 14. If the new plan is valid, execute it.
                    if validation_result.get("ok"):
                        logging.info(
                            "Executing %d accepted steps from replan",
                            len(valid_steps)
                        )

                        for index, step in enumerate(valid_steps):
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

                        # 15. Run post-check again.
                        post_result = post_checker(rows, case)

                        _write_trace(
                            trace_path,
                            "post_check",
                            response_id=response_id,
                            result=post_result
                        )

                    else:
                        _write_trace(
                            trace_path,
                            "error",
                            response_id=response_id,
                            error_type="RevalidationFailure",
                            message="Replanned plan is invalid.",
                            elapsed_seconds=time.monotonic() - start_time
                        )

                        logging.error("Replanned plan is invalid.")
                        return

                elif not post_result.get("ok"):
                    _write_trace(
                        trace_path,
                        "error",
                        response_id=response_id,
                        error_type="PostCheckFailure",
                        message="Post-check failed and no replanning attempted.",
                        elapsed_seconds=time.monotonic() - start_time
                    )

                    logging.error("Post-check failed and no replanning attempted.")
                    return

            else:
                _write_trace(
                    trace_path,
                    "post_check_skipped",
                    reason="Post-checker or case definition not supplied."
                )

            # 16. Save the output.
            _write_output(output_path, headers, rows)

            # 17. Calculate and record the output hash.
            output_hash = _sha256_file(output_path)

            elapsed_seconds = time.monotonic() - start_time

            _write_trace(
                trace_path,
                "completed",
                response_id=response_id,
                output_path=output_path,
                output_row_count=len(rows),
                sha256=output_hash,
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
