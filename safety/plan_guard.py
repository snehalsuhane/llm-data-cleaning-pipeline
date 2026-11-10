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
        if not isinstance(step, dict):
            error_message = f"Step at index {index} is not a dictionary."
            errors.append(error_message)
            rejected.append({"index": index, "rule": "ARG-1", "error": error_message})
            continue

        op = step.get("op")
        args = step.get("args", {})

        if not isinstance(args, dict):
            error_message = f"Arguments for step at index {index} are not a dictionary."
            errors.append(error_message)
            rejected.append({"index": index, "rule": "ARG-1", "error": error_message})
            continue

        if op not in valid_operations:
            error_message = f"Unknown operation '{op}'."
            errors.append(error_message)
            rejected.append({"index": index, "rule": "OP-1", "error": error_message})
            continue

        required_args = valid_operations[op]["required"]
        optional_args = valid_operations[op]["optional"]

        # Check for missing required arguments
        for arg in required_args:
            if arg not in args:
                error_message = f"Missing required argument '{arg}' for operation '{op}'."
                errors.append(error_message)
                rejected.append({"index": index, "rule": "ARG-1", "error": error_message})
                break
        else:
            # Check for unexpected arguments
            for arg in args:
                if arg not in required_args + optional_args:
                    error_message = f"Unexpected argument '{arg}' for operation '{op}'."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})
                    break

            # Check for correct types and existence in headers
            if op in ["trim", "lowercase"]:
                if not isinstance(args["columns"], list) or not all(isinstance(col, str) for col in args["columns"]):
                    error_message = f"Argument 'columns' for operation '{op}' must be a non-empty list of strings."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})
                elif not args["columns"]:
                    error_message = f"Argument 'columns' for operation '{op}' cannot be an empty list."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})
                elif not all(col in headers for col in args["columns"]):
                    error_message = f"One or more columns in 'columns' for operation '{op}' do not exist in headers."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})

            elif op == "normalise_dates":
                if not isinstance(args["column"], str) or args["column"] not in headers:
                    error_message = f"Argument 'column' for operation '{op}' must be a string and exist in headers."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})

            elif op == "map_values":
                if not isinstance(args["column"], str) or args["column"] not in headers:
                    error_message = f"Argument 'column' for operation '{op}' must be a string and exist in headers."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})
                if not isinstance(args["mapping"], dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in args["mapping"].items()):
                    error_message = f"Argument 'mapping' for operation '{op}' must be a dict of strings to strings."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})

            elif op == "fill_missing":
                if not isinstance(args["column"], str) or args["column"] not in headers:
                    error_message = f"Argument 'column' for operation '{op}' must be a string and exist in headers."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})
                if not isinstance(args["value"], str):
                    error_message = f"Argument 'value' for operation '{op}' must be a string."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})

            elif op == "cast_number":
                if not isinstance(args["column"], str) or args["column"] not in headers:
                    error_message = f"Argument 'column' for operation '{op}' must be a string and exist in headers."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})

            elif op == "dedupe":
                if not isinstance(args["keys"], list) or not all(isinstance(key, str) for key in args["keys"]):
                    error_message = f"Argument 'keys' for operation '{op}' must be a non-empty list of strings."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})
                elif not args["keys"]:
                    error_message = f"Argument 'keys' for operation '{op}' cannot be an empty list."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})
                elif not all(key in headers for key in args["keys"]):
                    error_message = f"One or more keys in 'keys' for operation '{op}' do not exist in headers."
                    errors.append(error_message)
                    rejected.append({"index": index, "rule": "ARG-1", "error": error_message})

            else:
                valid_steps.append(step)

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "rule": rejected[0]["rule"] if rejected else None,
        "valid_steps": valid_steps,
        "rejected": rejected
    }
