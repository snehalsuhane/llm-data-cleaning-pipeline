
import csv
import random
from datetime import date, timedelta
from pathlib import Path

# Reproducible generation
SEED = 42
NUM_DATASETS = 12
MIN_ROWS = 30
MAX_ROWS = 80

BASE_DIR = Path(__file__).resolve().parent
MESSY_DIR = BASE_DIR / "messy"
GOLD_DIR = BASE_DIR / "gold"

# Twelve different synthetic datasets
DATASETS = {
    "f01": {
        "columns": ["student_id", "name", "gender", "department", "joined"],
        "kind": "students",
    },
    "f02": {
        "columns": ["order_id", "customer", "status", "order_date", "amount"],
        "kind": "orders",
    },
    "f03": {
        "columns": ["reading_id", "sensor", "reading_date", "value", "unit"],
        "kind": "sensors",
    },
    "f04": {
        "columns": ["book_id", "title", "category", "price", "available"],
        "kind": "books",
    },
    "f05": {
        "columns": ["employee_id", "name", "department", "hire_date", "salary"],
        "kind": "employees",
    },
    "f06": {
        "columns": ["item_id", "item", "category", "quantity", "unit_price"],
        "kind": "inventory",
    },
    "f07": {
        "columns": ["visitor_id", "name", "visit_date", "location", "age"],
        "kind": "visitors",
    },
    "f08": {
        "columns": ["payment_id", "customer", "payment_date", "amount", "method"],
        "kind": "payments",
    },
    "f09": {
        "columns": ["vehicle_id", "model", "fuel_type", "service_date", "mileage"],
        "kind": "vehicles",
    },
    "f10": {
        "columns": ["record_id", "student_name", "attendance_date", "status", "class"],
        "kind": "attendance",
    },
    "f11": {
        "columns": ["incident_id", "reporter", "report_date", "category", "notes"],
        "kind": "incidents",
    },
    "f12": {
        "columns": ["sample_id", "batch", "reading_date", "value", "unit"],
        "kind": "batches",
    },
}

NAMES = [
    "Alice", "Bob", "Charlie", "David", "Eve",
    "Frank", "Grace", "Heidi", "Ivan", "Judy"
]

DEPARTMENTS = [
    "Computer Science", "Mathematics", "Physics", "Biology"
]

CATEGORIES = [
    "Electronics", "Furniture", "Clothing", "Books"
]

STATUSES = ["Pending", "Completed", "Cancelled"]

DATE_START = date(2023, 1, 1)


def random_date(rng):
    """Generate a deterministic date."""
    return DATE_START + timedelta(days=rng.randint(0, 365))


def make_row(kind, index, rng):
    """Generate one clean record."""

    if kind == "students":
        return [
            str(index + 1), rng.choice(NAMES),
            rng.choice(["Male", "Female"]),
            rng.choice(DEPARTMENTS),
            random_date(rng).isoformat()
        ]

    elif kind == "orders":
        return [
            str(index + 1), rng.choice(NAMES),
            rng.choice(STATUSES),
            random_date(rng).isoformat(),
            f"{rng.uniform(100, 9000):.2f}"
        ]

    elif kind == "sensors":
        return [
            str(index + 1), f"Sensor-{rng.randint(1, 8)}",
            random_date(rng).isoformat(),
            f"{rng.uniform(10, 100):.2f}",
            rng.choice(["Celsius", "Fahrenheit", "Kelvin"])
        ]

    elif kind == "books":
        return [
            str(index + 1), f"Book-{index + 1}",
            rng.choice(CATEGORIES),
            f"{rng.uniform(100, 2000):.2f}",
            rng.choice(["Yes", "No"])
        ]

    elif kind == "employees":
        return [
            str(index + 1), rng.choice(NAMES),
            rng.choice(DEPARTMENTS),
            random_date(rng).isoformat(),
            f"{rng.uniform(20000, 100000):.2f}"
        ]

    elif kind == "inventory":
        return [
            str(index + 1), f"Item-{index + 1}",
            rng.choice(CATEGORIES),
            str(rng.randint(1, 500)),
            f"{rng.uniform(10, 5000):.2f}"
        ]

    elif kind == "visitors":
        return [
            str(index + 1), rng.choice(NAMES),
            random_date(rng).isoformat(),
            rng.choice(["Delhi", "Mumbai", "Bhilai", "Raipur"]),
            str(rng.randint(18, 70))
        ]

    elif kind == "payments":
        return [
            str(index + 1), rng.choice(NAMES),
            random_date(rng).isoformat(),
            f"{rng.uniform(100, 10000):.2f}",
            rng.choice(["Cash", "Card", "UPI"])
        ]

    elif kind == "vehicles":
        return [
            str(index + 1),
            rng.choice(["Swift", "City", "Creta", "Nexon"]),
            rng.choice(["Petrol", "Diesel", "Electric"]),
            random_date(rng).isoformat(),
            str(rng.randint(1000, 150000))
        ]

    elif kind == "attendance":
        return [
            str(index + 1), rng.choice(NAMES),
            random_date(rng).isoformat(),
            rng.choice(["Present", "Absent"]),
            rng.choice(["A", "B", "C"])
        ]

    elif kind == "incidents":
        return [
            str(index + 1), rng.choice(NAMES),
            random_date(rng).isoformat(),
            rng.choice(["Wildlife", "Forest", "Illegal Logging"]),
            "Incident reported"
        ]

    elif kind == "batches":
        return [
            str(index + 1),
            f"BATCH-{(index % 5) + 1:02d}",
            random_date(rng).isoformat(),
            f"{rng.uniform(10, 100):.2f}",
            rng.choice(["Celsius", "Fahrenheit"])
        ]

    raise ValueError(f"Unknown dataset: {kind}")


def generate_clean_dataset(kind, num_rows, rng):
    return [
        make_row(kind, i, rng)
        for i in range(num_rows)
    ]


def introduce_faults(clean_rows, columns, rng):
    """Create a messy copy without changing the gold data."""

    rows = [row.copy() for row in clean_rows]
    column_index = {name: i for i, name in enumerate(columns)}

    # Duplicate rows
    for _ in range(max(1, len(clean_rows) // 10)):
        rows.append(rng.choice(clean_rows).copy())

    # Mixed date formats
    date_columns = [
        c for c in columns
        if "date" in c or c in ("joined", "hire_date")
    ]

    for column in date_columns:
        idx = column_index[column]

        for row in rows[:len(clean_rows) // 5]:
            parsed = date.fromisoformat(row[idx])
            row[idx] = parsed.strftime("%d/%m/%Y")

    # Extra spaces
    text_columns = [
        c for c in columns
        if c in {
            "name", "customer", "department", "title",
            "item", "reporter", "location", "student_name"
        }
    ]

    for column in text_columns:
        idx = column_index[column]

        for row in rows[:len(clean_rows) // 5]:
            row[idx] = f" {row[idx]} "

    # Inconsistent categorical values
    variants = {
        "gender": {"Male": "M", "Female": "F"},
        "status": {
            "Pending": "pending",
            "Completed": "COMPLETED",
            "Cancelled": "cancelled"
        },
        "fuel_type": {
            "Petrol": "petrol",
            "Diesel": "DIESEL",
            "Electric": "electric"
        },
        "available": {"Yes": "yes", "No": "NO"},
        "method": {
            "Cash": "cash",
            "Card": "CARD",
            "UPI": "upi"
        },
        "category": {
            "Electronics": "electronics",
            "Furniture": "FURNITURE",
            "Clothing": "clothing",
            "Books": "BOOKS"
        }
    }

    for column, mapping in variants.items():
        if column not in column_index:
            continue

        idx = column_index[column]

        for row in rows[:len(clean_rows) // 5]:
            if row[idx] in mapping:
                row[idx] = mapping[row[idx]]

    # Number formatting inconsistencies
    numeric_columns = [
        c for c in columns
        if c in {"amount", "salary", "price", "unit_price"}
    ]

    for column in numeric_columns:
        idx = column_index[column]

        for row in rows[:len(clean_rows) // 5]:
            try:
                value = float(row[idx])
                row[idx] = f"{value:,.2f}"
            except ValueError:
                pass

    # Missing values
    fillable_columns = [
        c for c in columns
        if c not in {
            "student_id", "order_id", "reading_id",
            "book_id", "employee_id", "item_id",
            "visitor_id", "payment_id", "vehicle_id",
            "record_id", "incident_id", "sample_id"
        }
    ]

    for column in fillable_columns:
        idx = column_index[column]
        row_index = rng.randrange(len(clean_rows))
        rows[row_index][idx] = ""

    # Completely empty rows
    rows.insert(len(rows) // 2, [""] * len(columns))

    return rows


def write_csv(filepath, columns, rows):
    filepath.parent.mkdir(parents=True, exist_ok=True)

    with filepath.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def main():
    MESSY_DIR.mkdir(parents=True, exist_ok=True)
    GOLD_DIR.mkdir(parents=True, exist_ok=True)

    for case_id, config in DATASETS.items():
        rng = random.Random(SEED + int(case_id[1:]))

        num_rows = rng.randint(MIN_ROWS, MAX_ROWS)

        clean_rows = generate_clean_dataset(
            config["kind"], num_rows, rng
        )

        messy_rows = introduce_faults(
            clean_rows, config["columns"], rng
        )

        write_csv(
            GOLD_DIR / f"{case_id}.csv",
            config["columns"],
            clean_rows
        )

        write_csv(
            MESSY_DIR / f"{case_id}.csv",
            config["columns"],
            messy_rows
        )

        print(
            f"{case_id}: {num_rows} clean rows, "
            f"{len(messy_rows)} messy rows"
        )

    print("\nSuccessfully generated all 12 datasets.")


if __name__ == "__main__":
    main()
