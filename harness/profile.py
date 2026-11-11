import csv
from collections import defaultdict

MAX_SAMPLE_ROWS = 15
MAX_DISTINCT_VALUES = 10
MAX_PROBLEMATIC_ROWS = 5


def infer_column_type(values):
    """Infer whether a column contains numbers or strings."""
    non_empty_values = [
        value.strip()
        for value in values
        if value is not None and value.strip() != ""
    ]

    if not non_empty_values:
        return "unknown"

    for value in non_empty_values:
        try:
            float(value.replace(",", ""))
        except ValueError:
            return "string"

    return "number"


def build_profile(csv_file_path):
    """
    Build a compact profile of a CSV file for the cleaning planner.

    Returns a dictionary containing:
    - headers: CSV column names
    - column_types: inferred type of each column
    - sample_rows: at most 15 sample rows
    - distinct_values: distinct values for short columns
    - missing_value_counts: count of missing values per column
    - empty_row_count: count of rows where all values are missing
    - duplicate_id_stats: statistics about duplicate IDs (assuming 'id' or '*_id' columns exist)
    - problematic_rows: up to 5 rows with issues (missing values, empty rows, duplicate IDs)
    """
    with open(
        csv_file_path,
        mode="r",
        newline="",
        encoding="utf-8-sig"
    ) as csvfile:

        reader = csv.DictReader(csvfile)

        headers = reader.fieldnames

        if not headers:
            raise ValueError("CSV file must contain a header row.")

        if len(headers) != len(set(headers)):
            raise ValueError("CSV file contains duplicate column names.")

        column_values = {header: [] for header in headers}
        distinct_values = {header: set() for header in headers}
        sample_rows = []
        problematic_rows = []
        missing_value_counts = {header: 0 for header in headers}
        empty_row_count = 0
        id_counts = defaultdict(lambda: defaultdict(int))
        seen_ids = defaultdict(set)

        for row_number, row in enumerate(reader, start=1):
            if None in row:
                raise ValueError("CSV row contains more values than the header.")

            row_has_missing = False
            row_is_empty = True

            for header in headers:
                value = row.get(header)

                if value is None:
                    value = ""

                column_values[header].append(value)
                distinct_values[header].add(value)

                if value.strip() == "":
                    missing_value_counts[header] += 1
                    row_has_missing = True
                else:
                    row_is_empty = False

                if header.endswith('_id'):
                    if value.strip() != "":
                        id_counts[header][value] += 1
                        if id_counts[header][value] > 1:
                            seen_ids[header].add(value)

            if row_is_empty:
                empty_row_count += 1

            if len(sample_rows) < MAX_SAMPLE_ROWS:
                sample_rows.append({
                    header: row.get(header) or ""
                    for header in headers
                })
            elif (row_has_missing or row_is_empty or any(seen_ids[header] for header in seen_ids)) and len(problematic_rows) < MAX_PROBLEMATIC_ROWS:
                problematic_rows.append({
                    "row_number": row_number,
                    **{header: row.get(header) or "" for header in headers}
                })

        column_types = {
            header: infer_column_type(values)
            for header, values in column_values.items()
        }

        short_column_values = {
            header: sorted(values)
            for header, values in distinct_values.items()
            if len(values) <= MAX_DISTINCT_VALUES
        }

        duplicate_id_stats = {
            header: {value: count for value, count in counts.items() if count > 1}
            for header, counts in id_counts.items()
        }

        return {
            "headers": headers,
            "column_types": column_types,
            "sample_rows": sample_rows,
            "distinct_values": short_column_values,
            "missing_value_counts": missing_value_counts,
            "empty_row_count": empty_row_count,
            "duplicate_id_stats": duplicate_id_stats,
            "problematic_rows": problematic_rows
        }
