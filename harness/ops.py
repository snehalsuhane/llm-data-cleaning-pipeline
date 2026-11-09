from datetime import datetime

def trim(columns, rows):
    trimmed_rows = []
    for row in rows:
        trimmed_row = {}
        for col in row:
            if col in columns and isinstance(row[col], str):
                trimmed_row[col] = row[col].strip()
            else:
                trimmed_row[col] = row[col]
        trimmed_rows.append(trimmed_row)
    return trimmed_rows

def lowercase(columns, rows):
    lowercased_rows = []
    for row in rows:
        lowercased_row = {}
        for col in row:
            if col in columns and isinstance(row[col], str):
                lowercased_row[col] = row[col].lower()
            else:
                lowercased_row[col] = row[col]
        lowercased_rows.append(lowercased_row)
    return lowercased_rows

def normalise_dates(column, rows):
    date_formats = ['%Y-%m-%d', '%d/%m/%Y', '%m-%d-%Y']
    normalised_rows = []
    
    for row in rows:
        normalised_row = {}
        for col in row:
            if col == column and isinstance(row[col], str):
                original_value = row[col]
                for date_format in date_formats:
                    try:
                        date_obj = datetime.strptime(original_value, date_format)
                        normalised_row[col] = date_obj.strftime('%Y-%m-%d')
                        break
                    except ValueError:
                        continue
                else:
                    # If all formats failed, preserve the original value
                    normalised_row[col] = original_value
            else:
                normalised_row[col] = row[col]
        normalised_rows.append(normalised_row)
    return normalised_rows

def map_values(column, mapping, rows):
    mapped_rows = []
    for row in rows:
        mapped_row = {}
        for col in row:
            if col == column and row[col] in mapping:
                mapped_row[col] = mapping[row[col]]
            else:
                mapped_row[col] = row[col]
        mapped_rows.append(mapped_row)
    return mapped_rows

def fill_missing(column, value, rows):
    filled_rows = []
    for row in rows:
        filled_row = {}
        for col in row:
            if col == column and (row[col] is None or row[col] == "" or row[col].strip() == ""):
                filled_row[col] = value
            else:
                filled_row[col] = row[col]
        filled_rows.append(filled_row)
    return filled_rows
