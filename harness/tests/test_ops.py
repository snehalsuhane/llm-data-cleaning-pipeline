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

    def test_lowercase(self):
        rows = [{'name': 'Alice', 'city': 'NEW YORK'}, {'name': 'Bob', 'city': 'Los Angeles'}]
        expected = [{'name': 'alice', 'city': 'new york'}, {'name': 'bob', 'city': 'los angeles'}]
        self.assertEqual(lowercase(['name', 'city'], rows), expected)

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

    def test_map_values(self):
        mapping = {'Alice': 'A', 'Bob': 'B'}
        rows = [{'name': 'Alice'}, {'name': 'Bob'}, {'name': 'Charlie'}]
        expected = [{'name': 'A'}, {'name': 'B'}, {'name': 'Charlie'}]
        self.assertEqual(map_values('name', mapping, rows), expected)

    def test_fill_missing(self):
        rows = [{'name': 'Alice', 'age': None}, {'name': 'Bob', 'age': ''}]
        expected = [{'name': 'Alice', 'age': 30}, {'name': 'Bob', 'age': 30}]
        self.assertEqual(fill_missing('age', 30, rows), expected)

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

    def test_drop_empty_rows(self):
        rows = [
            {'name': 'Alice', 'age': 30},
            {'name': '', 'age': None},
            {'name': 'Bob', 'age': 40}
        ]
        expected = [{'name': 'Alice', 'age': 30}, {'name': 'Bob', 'age': 40}]
        self.assertEqual(drop_empty_rows(rows), expected)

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

if __name__ == '__main__':
    unittest.main()
