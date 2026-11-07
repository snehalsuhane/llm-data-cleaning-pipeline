import csv
import random
from copy import deepcopy
from datetime import datetime, timedelta

# Set a fixed random seed for determinism
random.seed(42)

# Define constants
NUM_DATASETS = 12
MIN_ROWS = 30
MAX_ROWS = 80
COLUMNS = ["ID", "Name", "Date", "Value"]
NAMES = ["Alice", "Bob", "Charlie", "David", "Eve", "Frank", "Grace", "Heidi", "Ivan", "Judy"]
SPELLING_VARIATIONS = {
    "Alice": ["Alicce", "Alise"],
    "Bob": ["Bobb", "Bub"],
    "Charlie": ["Chrlie", "Chrliee"],
    "David": ["Davidd", "Daaivd"],
    "Eve": ["Eev", "Evve"],
    "Frank": ["Frrank", "Frraank"],
    "Grace": ["Graace", "Graaace"],
    "Heidi": ["Hedei", "Hedeii"],
    "Ivan": ["Ivann", "Ivaann"],
    "Judy": ["Juddy", "Juddyy"]
}

def generate_clean_dataset(num_rows):
    dataset = []
    for i in range(num_rows):
        name = random.choice(NAMES)
        days_offset = random.randint(0, 365)
        date = datetime(2023, 1, 1) + timedelta(days=days_offset)
        value = round(random.uniform(0.0, 100.0), 2)
        dataset.append([i + 1, name, date.strftime('%Y-%m-%d'), value])
    return dataset

def introduce_faults(dataset):
    num_rows = len(dataset)
    # Introduce duplicates
    for _ in range(num_rows // 10):
        duplicate_index = random.randint(0, num_rows - 1)
        dataset.append(deepcopy(dataset[duplicate_index]))

    # Introduce inconsistent dates
    for _ in range(num_rows // 10):
        index = random.randint(0, num_rows - 1)
        days_offset = random.randint(366, 730)
        dataset[index][2] = (datetime(2023, 1, 1) + timedelta(days=days_offset)).strftime('%Y-%m-%d')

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
        messy_dataset = introduce_faults(deepcopy(clean_dataset))

        clean_filename = f"data/gold/f{i+1:02d}.csv"
        messy_filename = f"data/messy/f{i+1:02d}.csv"

        write_csv(clean_filename, clean_dataset)
        write_csv(messy_filename, messy_dataset)

if __name__ == "__main__":
    main()
