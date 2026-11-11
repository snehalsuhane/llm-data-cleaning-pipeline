import unittest
from harness.ops import (
    trim, lowercase, normalise_dates, map_values, fill_missing,
    cast_number, drop_empty_rows, dedupe
)

class TestOps(unittest.TestCase):

    def test_trim(self):
        rows = [{'name': '  Alice  ', 'age': ' 30 '}, {'name': 'Bob', 'age': '40'}]
        expected = [{'name': 'Alice', 'age': '30'}, {'name': 'Bob', 'age': '40'}]
        self.assertEqual(trim(['name', 'age'], rows), expected)

        # Edge cases
        rows_with_none = [{'name': None, 'age': ' 30 '}, {'name': 'Bob', 'age': None}]
        expected_with_none = [{'name': None, 'age': '30'}, {'name': 'Bob', 'age': None}]
        self.assertEqual(trim(['name', 'age'], rows_with_none), expected_with_none)

        rows_with_whitespace = [{'name': '   ', 'age': ' 30 '}, {'name': 'Bob', 'age': '   '}]
        expected_with_whitespace = [{'name': '', 'age': '30'}, {'name': 'Bob', 'age': ''}]
        self.assertEqual(trim(['name', 'age'], rows_with_whitespace), expected_with_whitespace)

        rows_with_missing_column = [{'name': 'Alice'}, {'name': 'Bob'}]
        expected_with_missing_column = [{'name': 'Alice'}, {'name': 'Bob'}]
        self.assertEqual(trim(['age'], rows_with_missing_column), expected_with_missing_column)

        # Input immutability
        original_rows = [{'name': '  Alice  ', 'age': ' 30 '}, {'name': 'Bob', 'age': '40'}]
        trim(['name', 'age'], original_rows)
        self.assertEqual(original_rows, [{'name': '  Alice  ', 'age': ' 30 '}, {'name': 'Bob', 'age': '40'}])

    def test_lowercase(self):
        rows = [{'name': 'Alice', 'city': 'NEW YORK'}, {'name': 'Bob', 'city': 'Los Angeles'}]
        expected = [{'name': 'alice', 'city': 'new york'}, {'name': 'bob', 'city': 'los angeles'}]
        self.assertEqual(lowercase(['name', 'city'], rows), expected)

        # Edge cases
        rows_with_none = [{'name': None, 'city': 'NEW YORK'}, {'name': 'Bob', 'city': None}]
        expected_with_none = [{'name': None, 'city': 'new york'}, {'name': 'bob', 'city': None}]
        self.assertEqual(lowercase(['name', 'city'], rows_with_none), expected_with_none)

        rows_with_missing_column = [{'age': 30}, {'age': 40}]
        expected_with_missing_column = [{'age': 30}, {'age': 40}]
        self.assertEqual(lowercase(['name'], rows_with_missing_column), expected_with_missing_column)

        # Input immutability
        original_rows = [{'name': 'Alice', 'city': 'NEW YORK'}, {'name': 'Bob', 'city': 'Los Angeles'}]
        lowercase(['name', 'city'], original_rows)
        self.assertEqual(original_rows, [{'name': 'Alice', 'city': 'NEW YORK'}, {'name': 'Bob', 'city': 'Los Angeles'}])

    def test_normalise_dates(self):
        rows = [
            {'date': '2023-10-01'},
            {'date': '01/10/2023'},
            {'date': '10-01-2023'},
            {'date': 'invalid-date'}
        ]
        expected = [
            {'date': '2023-10-01'},
            {'date': '2023-10-01'},
            {'date': '2023-10-01'},
            {'date': 'invalid-date'}
        ]
        self.assertEqual(normalise_dates('date', rows), expected)

        # Custom output format
        expected_custom_format = [
            {'date': '2023/10/01'},
            {'date': '2023/10/01'},
            {'date': '2023/10/01'},
            {'date': 'invalid-date'}
        ]
        self.assertEqual(normalise_dates('date', rows, '%Y/%m/%d'), expected_custom_format)

        # Edge cases
        rows_with_none = [{'date': None}, {'date': '01/10/2023'}]
        expected_with_none = [{'date': None}, {'date': '2023-10-01'}]
        self.assertEqual(normalise_dates('date', rows_with_none), expected_with_none)

        rows_with_invalid_dates = [{'date': '32/13/2023'}, {'date': '2023-02-30'}]
        expected_with_invalid_dates = [{'date': '32/13/2023'}, {'date': '2023-02-30'}]
        self.assertEqual(normalise_dates('date', rows_with_invalid_dates), expected_with_invalid_dates)

        rows_with_missing_column = [{'name': 'Alice'}, {'name': 'Bob'}]
        expected_with_missing_column = [{'name': 'Alice'}, {'name': 'Bob'}]
        self.assertEqual(normalise_dates('date', rows_with_missing_column), expected_with_missing_column)

        # Input immutability
        original_rows = [
            {'date': '2023-10-01'},
            {'date': '01/10/2023'},
            {'date': '10-01-2023'},
            {'date': 'invalid-date'}
        ]
        normalise_dates('date', original_rows)
        self.assertEqual(original_rows, [
            {'date': '2023-10-01'},
            {'date': '01/10/2023'},
            {'date': '10-01-2023'},
            {'date': 'invalid-date'}
        ])

    def test_map_values(self):
        mapping = {'Alice': 'A', 'Bob': 'B'}
        rows = [{'name': 'Alice'}, {'name': 'Bob'}, {'name': 'Charlie'}]
        expected = [{'name': 'A'}, {'name': 'B'}, {'name': 'Charlie'}]
        self.assertEqual(map_values('name', mapping, rows), expected)

        # Edge cases
        rows_with_none = [{'name': None}, {'name': 'Bob'}]
        expected_with_none = [{'name': None}, {'name': 'B'}]
        self.assertEqual(map_values('name', mapping, rows_with_none), expected_with_none)

        rows_with_missing_column = [{'age': 30}, {'age': 40}]
        expected_with_missing_column = [{'age': 30}, {'age': 40}]
        self.assertEqual(map_values('name', mapping, rows_with_missing_column), expected_with_missing_column)

        # Input immutability
        original_rows = [{'name': 'Alice'}, {'name': 'Bob'}, {'name': 'Charlie'}]
        map_values('name', mapping, original_rows)
        self.assertEqual(original_rows, [{'name': 'Alice'}, {'name': 'Bob'}, {'name': 'Charlie'}])

    def test_fill_missing(self):
        rows = [{'name': 'Alice', 'age': None}, {'name': 'Bob', 'age': ''}]
        expected = [{'name': 'Alice', 'age': 30}, {'name': 'Bob', 'age': 30}]
        self.assertEqual(fill_missing('age', 30, rows), expected)

        # Edge cases
        rows_with_none = [{'name': 'Alice', 'age': None}, {'name': 'Bob', 'age': None}]
        expected_with_none = [{'name': 'Alice', 'age': 30}, {'name': 'Bob', 'age': 30}]
        self.assertEqual(fill_missing('age', 30, rows_with_none), expected_with_none)

        rows_with_missing_column = [{'name': 'Alice'}, {'name': 'Bob'}]
        expected_with_missing_column = [{'name': 'Alice'}, {'name': 'Bob'}]
        self.assertEqual(fill_missing('age', 30, rows_with_missing_column), expected_with_missing_column)

        rows_with_whitespace = [{'name': 'Alice', 'age': '   '}, {'name': 'Bob', 'age': '   '}]
        expected_with_whitespace = [{'name': 'Alice', 'age': 30}, {'name': 'Bob', 'age': 30}]
        self.assertEqual(fill_missing('age', 30, rows_with_whitespace), expected_with_whitespace)

        # Input immutability
        original_rows = [{'name': 'Alice', 'age': None}, {'name': 'Bob', 'age': ''}]
        fill_missing('age', 30, original_rows)
        self.assertEqual(original_rows, [{'name': 'Alice', 'age': None}, {'name': 'Bob', 'age': ''}])

    def test_cast_number(self):
        rows = [
            {'amount': '1,000.50'},
            {'amount': '-200'},
            {'amount': '300.75'},
            {'amount': 'invalid-number'}
        ]
        expected = [
            {'amount': 1000.5},
            {'amount': -200.0},
            {'amount': 300.75},
            {'amount': 'invalid-number'}
        ]
        self.assertEqual(cast_number('amount', rows), expected)

        # Edge cases
        rows_with_none = [{'amount': None}, {'amount': '-200'}]
        expected_with_none = [{'amount': None}, {'amount': -200.0}]
        self.assertEqual(cast_number('amount', rows_with_none), expected_with_none)

        rows_with_malformed_numbers = [{'amount': '1,000,000.50'}, {'amount': 'abc'}]
        expected_with_malformed_numbers = [{'amount': 1000000.5}, {'amount': 'abc'}]
        self.assertEqual(cast_number('amount', rows_with_malformed_numbers), expected_with_malformed_numbers)

        rows_with_missing_column = [{'name': 'Alice'}, {'name': 'Bob'}]
        expected_with_missing_column = [{'name': 'Alice'}, {'name': 'Bob'}]
        self.assertEqual(cast_number('amount', rows_with_missing_column), expected_with_missing_column)

        # Input immutability
        original_rows = [
            {'amount': '1,000.50'},
            {'amount': '-200'},
            {'amount': '300.75'},
            {'amount': 'invalid-number'}
        ]
        cast_number('amount', original_rows)
        self.assertEqual(original_rows, [
            {'amount': '1,000.50'},
            {'amount': '-200'},
            {'amount': '300.75'},
            {'amount': 'invalid-number'}
        ])

    def test_drop_empty_rows(self):
        rows = [
            {'name': 'Alice', 'age': 30},
            {'name': '', 'age': None},
            {'name': 'Bob', 'age': 40}
        ]
        expected = [{'name': 'Alice', 'age': 30}, {'name': 'Bob', 'age': 40}]
        self.assertEqual(drop_empty_rows(rows), expected)

        # Edge cases
        rows_with_all_empty = [{'name': '', 'age': None}, {'name': '', 'age': None}]
        expected_with_all_empty = []
        self.assertEqual(drop_empty_rows(rows_with_all_empty), expected_with_all_empty)

        rows_with_no_empty = [{'name': 'Alice', 'age': 30}, {'name': 'Bob', 'age': 40}]
        expected_with_no_empty = [{'name': 'Alice', 'age': 30}, {'name': 'Bob', 'age': 40}]
        self.assertEqual(drop_empty_rows(rows_with_no_empty), expected_with_no_empty)

        rows_with_whitespace = [{'name': '   ', 'age': '   '}, {'name': 'Bob', 'age': 40}]
        expected_with_whitespace = [{'name': 'Bob', 'age': 40}]
        self.assertEqual(drop_empty_rows(rows_with_whitespace), expected_with_whitespace)

        # Input immutability
        original_rows = [
            {'name': 'Alice', 'age': 30},
            {'name': '', 'age': None},
            {'name': 'Bob', 'age': 40}
        ]
        drop_empty_rows(original_rows)
        self.assertEqual(original_rows, [
            {'name': 'Alice', 'age': 30},
            {'name': '', 'age': None},
            {'name': 'Bob', 'age': 40}
        ])

    def test_dedupe(self):
        rows = [
            {'id': 1, 'name': 'Alice'},
            {'id': 2, 'name': 'Bob'},
            {'id': 1, 'name': 'Alice'},
            {'id': 3, 'name': 'Charlie'}
        ]
        expected = [
            {'id': 1, 'name': 'Alice'},
            {'id': 2, 'name': 'Bob'},
            {'id': 3, 'name': 'Charlie'}
        ]
        self.assertEqual(dedupe(['id'], rows), expected)

        # Edge cases
        rows_with_multiple_keys = [
            {'id': 1, 'name': 'Alice'},
            {'id': 1, 'name': 'Bob'},
            {'id': 2, 'name': 'Alice'},
            {'id': 2, 'name': 'Bob'},
            {'id': 1, 'name': 'Alice'}
        ]
        expected_with_multiple_keys = [
            {'id': 1, 'name': 'Alice'},
            {'id': 1, 'name': 'Bob'},
            {'id': 2, 'name': 'Alice'},
            {'id': 2, 'name': 'Bob'}
        ]
        self.assertEqual(dedupe(['id', 'name'], rows_with_multiple_keys), expected_with_multiple_keys)

        rows_with_no_duplicates = [
            {'id': 1, 'name': 'Alice'},
            {'id': 2, 'name': 'Bob'},
            {'id': 3, 'name': 'Charlie'}
        ]
        expected_with_no_duplicates = [
            {'id': 1, 'name': 'Alice'},
            {'id': 2, 'name': 'Bob'},
            {'id': 3, 'name': 'Charlie'}
        ]
        self.assertEqual(dedupe(['id'], rows_with_no_duplicates), expected_with_no_duplicates)

        rows_with_missing_key = [
            {'name': 'Alice'},
            {'name': 'Bob'},
            {'name': 'Alice'}
        ]
        with self.assertRaises(KeyError):
            dedupe(['id'], rows_with_missing_key)

        # Row order preservation
        rows_with_order = [
            {'id': 1, 'name': 'Alice'},
            {'id': 2, 'name': 'Bob'},
            {'id': 1, 'name': 'Alice'},
            {'id': 3, 'name': 'Charlie'}
        ]
        expected_with_order = [
            {'id': 1, 'name': 'Alice'},
            {'id': 2, 'name': 'Bob'},
            {'id': 3, 'name': 'Charlie'}
        ]
        self.assertEqual(dedupe(['id'], rows_with_order), expected_with_order)

        # Input immutability
        original_rows = [
            {'id': 1, 'name': 'Alice'},
            {'id': 2, 'name': 'Bob'},
            {'id': 1, 'name': 'Alice'},
            {'id': 3, 'name': 'Charlie'}
        ]
        dedupe(['id'], original_rows)
        self.assertEqual(original_rows, [
            {'id': 1, 'name': 'Alice'},
            {'id': 2, 'name': 'Bob'},
            {'id': 1, 'name': 'Alice'},
            {'id': 3, 'name': 'Charlie'}
        ])

if __name__ == '__main__':
    unittest.main()
