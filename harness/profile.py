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
    """Build a compact CSV profile for the cleaning planner."""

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
        missing_value_counts = {header: 0 for header in headers}

        sample_rows = []
        empty_row_count = 0

        id_columns = [
            header for header in headers
            if header == "id" or header.endswith("_id")
        ]

        id_counts = defaultdict(lambda: defaultdict(int))

        issue_examples = {
            "empty": [],
            "missing": [],
            "duplicate": []
        }

        for row_number, row in enumerate(reader, start=1):
            if None in row:
                raise ValueError(
                    "CSV row contains more values than the header."
                )

            cleaned_row = {
                header: row.get(header) or ""
                for header in headers
            }

            row_has_missing = False
            row_is_empty = True
            row_has_duplicate = False

            for header in headers:
                value = cleaned_row[header]

                column_values[header].append(value)
                distinct_values[header].add(value)

                if value.strip() == "":
                    missing_value_counts[header] += 1
                    row_has_missing = True
                else:
                    row_is_empty = False

                if header in id_columns and value.strip():
                    identifier = value.strip()

                    id_counts[header][identifier] += 1

                    if id_counts[header][identifier] > 1:
                        row_has_duplicate = True

            if row_is_empty:
                empty_row_count += 1

            if len(sample_rows) < MAX_SAMPLE_ROWS:
                sample_rows.append(cleaned_row)

            example = {
                "row_number": row_number,
                **cleaned_row
            }

            if row_is_empty:
                category = "empty"
            elif row_has_duplicate:
                category = "duplicate"
            elif row_has_missing:
                category = "missing"
            else:
                category = None

            if category and len(issue_examples[category]) < MAX_PROBLEMATIC_ROWS:
                issue_examples[category].append(example)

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
            header: {
                value: count
                for value, count in counts.items()
                if count > 1
            }
            for header, counts in id_counts.items()
        }

        # Select examples across different issue categories.
        problematic_rows = []
        selected_rows = set()

        for category in ("empty", "missing", "duplicate"):
            for example in issue_examples[category][:1]:
                row_number = example["row_number"]

                if row_number not in selected_rows:
                    problematic_rows.append(example)
                    selected_rows.add(row_number)

        # Fill remaining slots with other problematic examples.
        for category in ("empty", "missing", "duplicate"):
            for example in issue_examples[category]:
                if len(problematic_rows) >= MAX_PROBLEMATIC_ROWS:
                    break

                row_number = example["row_number"]

                if row_number not in selected_rows:
                    problematic_rows.append(example)
                    selected_rows.add(row_number)

        problematic_rows.sort(key=lambda row: row["row_number"])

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