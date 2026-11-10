def validate_plan(steps, headers, rows):
    valid_operations = {
        "trim": {"required": ["columns"], "optional": []},
        "lowercase": {"required": ["columns"], "optional": []},
        "normalise_dates": {"required": ["column"], "optional": ["output_format"]},
        "map_values": {"required": ["column", "mapping"], "optional": []},
        "fill_missing": {"required": ["column", "value"], "optional": []},
        "cast_number": {"required": ["column"], "optional": []},
        "drop_empty_rows": {"required": [], "optional": []},
        "dedupe": {"required": ["keys"], "optional": []},
    }

    errors = []
    rejected = []
    valid_steps = []

    for index, step in enumerate(steps):
        result = _check_step(step, headers, valid_operations)
        if result is None:
            valid_steps.append(step)
        else:
            rule, error_message = result
            errors.append(error_message)
            rejected.append({"index": index, "rule": rule, "error": error_message})

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "rule": rejected[0]["rule"] if rejected else None,
        "valid_steps": valid_steps,
        "rejected": rejected
    }


def _check_step(step, headers, valid_operations):
    if not isinstance(step, dict):
        return "ARG-1", "Step is not a dictionary."

    op = step.get("op")
    args = step.get("args", {})

    if not isinstance(args, dict):
        return "ARG-1", "Arguments for step are not a dictionary."

    if op not in valid_operations:
        return "OP-1", f"Unknown operation '{op}'."

    required_args = valid_operations[op]["required"]
    optional_args = valid_operations[op]["optional"]

    # Check for missing required arguments
    for arg in required_args:
        if arg not in args:
            return "ARG-1", f"Missing required argument '{arg}' for operation '{op}'."

    # Check for unexpected arguments
    for arg in args:
        if arg not in required_args + optional_args:
            return "ARG-1", f"Unexpected argument '{arg}' for operation '{op}'."

    # Check for correct types and existence in headers
    if op in ["trim", "lowercase"]:
        if not isinstance(args["columns"], list) or not all(isinstance(col, str) for col in args["columns"]):
            return "ARG-1", f"Argument 'columns' for operation '{op}' must be a non-empty list of strings."
        elif not args["columns"]:
            return "ARG-1", f"Argument 'columns' for operation '{op}' cannot be an empty list."
        elif not all(col in headers for col in args["columns"]):
            return "ARG-1", f"One or more columns in 'columns' for operation '{op}' do not exist in headers."

    elif op == "normalise_dates":
        if not isinstance(args["column"], str) or args["column"] not in headers:
            return "ARG-1", f"Argument 'column' for operation '{op}' must be a string and exist in headers."

    elif op == "map_values":
        if not isinstance(args["column"], str) or args["column"] not in headers:
            return "ARG-1", f"Argument 'column' for operation '{op}' must be a string and exist in headers."
        if not isinstance(args["mapping"], dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in args["mapping"].items()):
            return "ARG-1", f"Argument 'mapping' for operation '{op}' must be a dict of strings to strings."

    elif op == "fill_missing":
        if not isinstance(args["column"], str) or args["column"] not in headers:
            return "ARG-1", f"Argument 'column' for operation '{op}' must be a string and exist in headers."
        if not isinstance(args["value"], str):
            return "ARG-1", f"Argument 'value' for operation '{op}' must be a string."

    elif op == "cast_number":
        if not isinstance(args["column"], str) or args["column"] not in headers:
            return "ARG-1", f"Argument 'column' for operation '{op}' must be a string and exist in headers."

    elif op == "dedupe":
        if not isinstance(args["keys"], list) or not all(isinstance(key, str) for key in args["keys"]):
            return "ARG-1", f"Argument 'keys' for operation '{op}' must be a non-empty list of strings."
        elif not args["keys"]:
            return "ARG-1", f"Argument 'keys' for operation '{op}' cannot be an empty list."
        elif not all(key in headers for key in args["keys"]):
            return "ARG-1", f"One or more keys in 'keys' for operation '{op}' do not exist in headers."

    return None
