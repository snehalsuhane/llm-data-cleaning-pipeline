import csv
from collections import defaultdict

def infer_column_type(column_values):
    types = set()
    for value in column_values:
        if value == '':
            continue
        try:
            float(value)
            types.add(float)
        except ValueError:
            types.add(str)
    if len(types) == 1:
        return list(types)[0]
    else:
        return str

def is_short_column(column_values):
    unique_values = set(column_values)
    return len(unique_values) <= 10

def build_profile(csv_file_path):
    with open(csv_file_path, mode='r', newline='', encoding='utf-8') as csvfile:
        reader = csv.reader(csvfile)
        headers = next(reader)
        
        column_types = {}
        column_samples = defaultdict(list)
        column_distinct_values = defaultdict(set)
        
        for row in reader:
            for idx, value in enumerate(row):
                column_samples[idx].append(value)
                column_distinct_values[idx].add(value)
            
            if len(column_samples[0]) >= 15:
                break
        
        for idx, header in enumerate(headers):
            column_values = column_samples[idx]
            column_types[header] = infer_column_type(column_values)
        
        profile = {
            'headers': headers,
            'column_types': column_types,
            'sample_rows': [dict(zip(headers, row)) for row in zip(*column_samples.values())[:15]],
            'distinct_values': {headers[idx]: list(values) for idx, values in column_distinct_values.items() if is_short_column(column_values)}
        }
        
        return profile

# Example usage
if __name__ == "__main__":
    # Create a temporary CSV file for testing
    import tempfile
    import os
    
    temp_csv_content = """name,age,city
John Doe,30,New York
Jane Smith,25,Los Angeles
,Bob,Chicago
Alice,28,
Charlie,35,New York
David,40,Los Angeles
Eve,22,Chicago
Frank,33,New York
Grace,29,Los Angeles
Hannah,27,Chicago
Ian,31,New York
Judy,26,Los Angeles
Karl,34,Chicago
Lily,24,New York
Mona,32,Los Angeles
Nina,23,Chicago
Oliver,36,New York
Paul,21,Los Angeles
Quinn,37,Chicago
Rachel,20,New York
Sam,38,Los Angeles
Tina,28,Chicago
"""
    
    with tempfile.NamedTemporaryFile(delete=False, mode='w', newline='', encoding='utf-8') as temp_csv:
        temp_csv.write(temp_csv_content)
        temp_csv_path = temp_csv.name
    
    profile = build_profile(temp_csv_path)
    print(profile)
    
    # Clean up the temporary file
    os.remove(temp_csv_path)
