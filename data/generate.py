import csv
import random
from datetime import datetime, timedelta

# Set a fixed random seed for determinism
random.seed(42)

# Define constants
NUM_DATASETS = 12
MIN_ROWS = 30
MAX_ROWS = 80
COLUMNS = ["ID", "Name", "Date", "Value"]
SPELLING_VARIATIONS = {
    "Alice": ["Alicce", "Alise"],
    "Bob": ["Bobb", "Bub"],
    "Charlie": ["Chrlie", "Chrliee"]
}

def generate_clean_dataset(num_rows):
    dataset = []
    for i in range(num_rows):
        name = random.choice(COLUMNS[1:])
        date = (datetime.now() - timedelta(days=random.randint(0, 365))).strftime('%Y-%m-%d')
        value = round(random.uniform(0.0, 100.0), 2)
        dataset.append([i + 1, name, date, value])
    return dataset

def introduce_faults(dataset):
    num_rows = len(dataset)
    # Introduce duplicates
    for _ in range(num_rows // 10):
        duplicate_index = random.randint(0, num_rows - 1)
        dataset.append(dataset[duplicate_index])

    # Introduce inconsistent dates
    for _ in range(num_rows // 10):
        index = random.randint(0, num_rows - 1)
        dataset[index][2] = (datetime.now() - timedelta(days=random.randint(366, 730))).strftime('%Y-%m-%d')

    # Introduce extra spaces
    for _ in range(num_rows // 10):
        index = random.randint(0, num_rows - 1)
        col_index = random.randint(1, 3)
        dataset[index][col_index] = f" {dataset[index][col_index]} "

    # Introduce spelling variations
    for _ in range(num_rows // 10):
        index = random.randint(0, num_rows - 1)
        if dataset[index][1] in SPELLING_VARIATIONS:
            dataset[index][1] = random.choice(SPELLING_VARIATIONS[dataset[index][1]])

    # Introduce missing values
    for _ in range(num_rows // 10):
        index = random.randint(0, num_rows - 1)
        col_index = random.randint(1, 3)
        dataset[index][col_index] = ''

    return dataset

def write_csv(filename, data):
    with open(filename, mode='w', newline='') as file:
        writer = csv.writer(file)
        writer.writerow(COLUMNS)
        writer.writerows(data)

def main():
    for i in range(NUM_DATASETS):
        num_rows = random.randint(MIN_ROWS, MAX_ROWS)
        clean_dataset = generate_clean_dataset(num_rows)
        messy_dataset = introduce_faults(clean_dataset.copy())

        clean_filename = f"data/clean_{i+1}.csv"
        messy_filename = f"data/messy_{i+1}.csv"

        write_csv(clean_filename, clean_dataset)
        write_csv(messy_filename, messy_dataset)

if __name__ == "__main__":
    main()
