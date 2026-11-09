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
