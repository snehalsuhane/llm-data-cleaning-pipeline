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
