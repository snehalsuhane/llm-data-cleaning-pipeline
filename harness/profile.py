
import csv


MAX_SAMPLE_ROWS = 15
MAX_DISTINCT_VALUES = 10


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

        for row in reader:
            if None in row:
                raise ValueError("CSV row contains more values than the header.")

            for header in headers:
                value = row.get(header)

                if value is None:
                    value = ""

                column_values[header].append(value)
                distinct_values[header].add(value)

            if len(sample_rows) < MAX_SAMPLE_ROWS:
                sample_rows.append({
                    header: row.get(header) or ""
                    for header in headers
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

        return {
            "headers": headers,
            "column_types": column_types,
            "sample_rows": sample_rows,
            "distinct_values": short_column_values
        }
