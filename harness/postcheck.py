"""Module for performing post-checks on data rows."""

from datetime import datetime

def post_check(rows: list[dict], case: dict) -> dict:
    """
    Perform post-checks on the given rows based on the case configuration.

    Args:
        rows (list[dict]): List of dictionaries representing rows of data.
        case (dict): Dictionary containing the case configuration.

    Returns:
        dict: A dictionary with keys 'ok' (boolean) and 'failures' (list of strings).
    """
    failures = []
    checks = case.get("post_checks", {})

    # Check for duplicate keys
    key_columns = checks.get("key_columns", [])
    if key_columns:
        seen_keys = set()
        for i, row in enumerate(rows, start=2):
            key_tuple = tuple(row.get(col, "") for col in key_columns)
            if key_tuple in seen_keys:
                failures.append(f"Duplicate key at row {i}: {key_tuple}")
            seen_keys.add(key_tuple)

    # Validate dates
    date_columns = checks.get("date_columns", [])
    date_formats = ("%Y-%m-%d", "%d/%m/%Y", "%m-%d-%Y")
    for i, row in enumerate(rows, start=2):
        for col in date_columns:
            date_str = str(row.get(col, "")).strip()
            if date_str:
                valid_date = False
                for fmt in date_formats:
                    try:
                        datetime.strptime(date_str, fmt)
                        valid_date = True
                        break
                    except ValueError:
                        continue
                if not valid_date:
                    failures.append(f"Invalid date at row {i}, column {col}: {date_str}")

    # Check for non-empty required columns
    required_columns = checks.get("required_columns", [])
    for i, row in enumerate(rows, start=2):
        for col in required_columns:
            value = row.get(col, "")
            if value is None or str(value).strip() == "":
                failures.append(f"Missing value at row {i}, column {col}")

    return {
        "ok": len(failures) == 0,
        "failures": failures
    }
