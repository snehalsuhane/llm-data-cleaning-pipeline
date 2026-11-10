import csv
import hashlib

def sha256_file(path):
    """Calculate the SHA-256 hash of a file."""
    digest = hashlib.sha256()
    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()

def score_cells(output_csv, gold_csv, key_columns):
    """Score the output CSV against the gold CSV based on key columns."""
    def parse_value(value):
        """Parse a value as a number if possible, otherwise return the stripped string."""
        value = value.strip()
        try:
            return float(value)
        except ValueError:
            return value

    def read_csv_to_dict(csv_file, key_columns):
        """Read a CSV file and convert it to a dictionary indexed by key columns."""
        with open(csv_file, mode="r", newline="", encoding="utf-8-sig") as csvfile:
            reader = csv.DictReader(csvfile)
            result = {}
            for row in reader:
                key = tuple(row[col] for col in key_columns)
                if key not in result:
                    result[key] = []
                result[key].append(row)
            return result

    output_dict = read_csv_to_dict(output_csv, key_columns)
    gold_dict = read_csv_to_dict(gold_csv, key_columns)

    correct_cells = 0
    gold_cells = 0
    missing_rows = 0
    extra_rows = 0

    # Count extra rows
    for key, output_rows in output_dict.items():
        if key not in gold_dict:
            extra_rows += len(output_rows)
        else:
            extra_rows += len(output_rows) - 1

    for key, gold_rows in gold_dict.items():
        output_rows = output_dict.get(key, [])
        if output_rows:
            output_row = output_rows[0]
            for col in gold_rows[0]:
                gold_value = parse_value(gold_rows[0][col])
                output_value = parse_value(output_row.get(col, ""))
                if gold_value == output_value:
                    correct_cells += 1
                gold_cells += 1
        else:
            missing_rows += 1
            gold_cells += len(gold_rows[0])

    cell_accuracy = correct_cells / gold_cells if gold_cells > 0 else 0

    return {
        "cell_accuracy": cell_accuracy,
        "correct_cells": correct_cells,
        "gold_cells": gold_cells,
        "missing_rows": missing_rows,
        "extra_rows": extra_rows
    }
