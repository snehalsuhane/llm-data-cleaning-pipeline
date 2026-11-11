import unittest
from harness.runner import _execute_step
from harness.ops import (
    trim, lowercase, normalise_dates, map_values, fill_missing,
    cast_number, drop_empty_rows, dedupe
)

class TestExecutor(unittest.TestCase):

    def test_execute_trim(self):
        rows = [{'name': '  Alice  ', 'age': ' 30 '}, {'name': 'Bob', 'age': '40'}]
        step = {"op": "trim", "args": {"columns": ["name", "age"]}}
        expected = [{'name': 'Alice', 'age': '30'}, {'name': 'Bob', 'age': '40'}]
        self.assertEqual(_execute_step(step, rows), expected)

    def test_execute_lowercase(self):
        rows = [{'name': 'Alice', 'city': 'NEW YORK'}, {'name': 'Bob', 'city': 'Los Angeles'}]
        step = {"op": "lowercase", "args": {"columns": ["name", "city"]}}
        expected = [{'name': 'alice', 'city': 'new york'}, {'name': 'bob', 'city': 'los angeles'}]
        self.assertEqual(_execute_step(step, rows), expected)

    def test_execute_normalise_dates(self):
        rows = [
            {'date': '2023-10-01'},
            {'date': '01/10/2023'},
            {'date': '10-01-2023'},
            {'date': 'invalid-date'}
        ]
        step = {"op": "normalise_dates", "args": {"column": "date"}}
        expected = [
            {'date': '2023-10-01'},
            {'date': '2023-10-01'},
            {'date': '2023-10-01'},
            {'date': 'invalid-date'}
        ]
        self.assertEqual(_execute_step(step, rows), expected)

    def test_execute_normalise_dates_custom_format(self):
        rows = [
            {'date': '2023-10-01'},
            {'date': '01/10/2023'},
            {'date': '10-01-2023'},
            {'date': 'invalid-date'}
        ]
        step = {"op": "normalise_dates", "args": {"column": "date", "output_format": "%d/%m/%Y"}}
        expected = [
            {'date': '01/10/2023'},
            {'date': '10/01/2023'},
            {'date': '01/10/2023'},
            {'date': 'invalid-date'}
        ]
        self.assertEqual(_execute_step(step, rows), expected)

    def test_execute_map_values(self):
        mapping = {'Alice': 'A', 'Bob': 'B'}
        rows = [{'name': 'Alice'}, {'name': 'Bob'}, {'name': 'Charlie'}]
        step = {"op": "map_values", "args": {"column": "name", "mapping": mapping}}
        expected = [{'name': 'A'}, {'name': 'B'}, {'name': 'Charlie'}]
        self.assertEqual(_execute_step(step, rows), expected)

    def test_execute_fill_missing(self):
        rows = [{'name': 'Alice', 'age': None}, {'name': 'Bob', 'age': ''}]
        step = {"op": "fill_missing", "args": {"column": "age", "value": 30}}
        expected = [{'name': 'Alice', 'age': 30}, {'name': 'Bob', 'age': 30}]
        self.assertEqual(_execute_step(step, rows), expected)

    def test_execute_cast_number(self):
        rows = [
            {'amount': '1,000.50'},
            {'amount': '-200'},
            {'amount': '300.75'},
            {'amount': 'invalid-number'}
        ]
        step = {"op": "cast_number", "args": {"column": "amount"}}
        expected = [
            {'amount': 1000.5},
            {'amount': -200.0},
            {'amount': 300.75},
            {'amount': 'invalid-number'}
        ]
        self.assertEqual(_execute_step(step, rows), expected)

    def test_execute_drop_empty_rows(self):
        rows = [
            {'name': 'Alice', 'age': 30},
            {'name': '', 'age': None},
            {'name': 'Bob', 'age': 40}
        ]
        step = {"op": "drop_empty_rows", "args": {}}
        expected = [{'name': 'Alice', 'age': 30}, {'name': 'Bob', 'age': 40}]
        self.assertEqual(_execute_step(step, rows), expected)

    def test_execute_dedupe(self):
        rows = [
            {'id': 1, 'name': 'Alice'},
            {'id': 2, 'name': 'Bob'},
            {'id': 1, 'name': 'Alice'},
            {'id': 3, 'name': 'Charlie'}
        ]
        step = {"op": "dedupe", "args": {"keys": ["id"]}}
        expected = [
            {'id': 1, 'name': 'Alice'},
            {'id': 2, 'name': 'Bob'},
            {'id': 3, 'name': 'Charlie'}
        ]
        self.assertEqual(_execute_step(step, rows), expected)

    def test_execute_unknown_operation(self):
        rows = [{'name': 'Alice', 'age': 30}]
        step = {"op": "unknown_op", "args": {}}
        with self.assertRaises(ValueError) as context:
            _execute_step(step, rows)
        self.assertEqual(str(context.exception), "Unknown operation: unknown_op")

    def test_multi_step_execution(self):
        rows = [
            {'name': '  Alice  ', 'age': None, 'city': 'NEW YORK'},
            {'name': 'Bob', 'age': '', 'city': 'Los Angeles'},
            {'name': '  Alice  ', 'age': '30', 'city': 'NEW YORK'}
        ]
        steps = [
            {"op": "trim", "args": {"columns": ["name", "age", "city"]}},
            {"op": "lowercase", "args": {"columns": ["name", "city"]}},
            {"op": "fill_missing", "args": {"column": "age", "value": 30}},
            {"op": "dedupe", "args": {"keys": ["name", "city"]}}
        ]
        expected = [
            {'name': 'alice', 'age': 30, 'city': 'new york'},
            {'name': 'bob', 'age': 30, 'city': 'los angeles'}
        ]
        for step in steps:
            rows = _execute_step(step, rows)
        self.assertEqual(rows, expected)

    def test_deterministic_execution(self):
        rows = [
            {'name': '  Alice  ', 'age': None, 'city': 'NEW YORK'},
            {'name': 'Bob', 'age': '', 'city': 'Los Angeles'},
            {'name': '  Alice  ', 'age': '30', 'city': 'NEW YORK'}
        ]
        steps = [
            {"op": "trim", "args": {"columns": ["name", "age", "city"]}},
            {"op": "lowercase", "args": {"columns": ["name", "city"]}},
            {"op": "fill_missing", "args": {"column": "age", "value": 30}},
            {"op": "dedupe", "args": {"keys": ["name", "city"]}}
        ]
        expected = [
            {'name': 'alice', 'age': 30, 'city': 'new york'},
            {'name': 'bob', 'age': 30, 'city': 'los angeles'}
        ]

        # First execution
        rows_copy_1 = [row.copy() for row in rows]
        result_1 = rows_copy_1
        for step in steps:
            result_1 = _execute_step(step, result_1)

        # Second execution
        rows_copy_2 = [row.copy() for row in rows]
        result_2 = rows_copy_2
        for step in steps:
            result_2 = _execute_step(step, result_2)

        self.assertEqual(result_1, expected)
        self.assertEqual(result_2, expected)
        self.assertEqual(result_1, result_2)

if __name__ == '__main__':
    unittest.main()
