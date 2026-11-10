import unittest
import json
from pathlib import Path
from harness.runner import _execute_step

class TestReferencePlans(unittest.TestCase):

    def _convert_step(self, step):
        """Convert step format from {'operation': '...', ...} to {'op': '...', 'args': {...}} without mutating the original step."""
        return {'op': step['operation'], 'args': {k: v for k, v in step.items() if k != 'operation'}}

    def _load_case(self, case_path):
        """Load a case from a JSON file."""
        with open(case_path, 'r', encoding='utf-8') as file:
            case_data = json.load(file)
        return case_data

    def _execute_plan(self, steps, rows):
        """Execute a list of steps on the given rows."""
        for step in steps:
            rows = _execute_step(step, rows)
        return rows

    def _rows_to_dict(self, rows, columns):
        """Convert list of rows to list of dictionaries using the given columns."""
        return [dict(zip(columns, row)) for row in rows]

    def _normalize_rows(self, rows):
        """Normalize rows to CSV-style strings, treating None as empty strings."""
        normalized_rows = []
        for row in rows:
            normalized_row = {col: str(value) if value is not None else "" for col, value in row.items()}
            normalized_rows.append(normalized_row)
        return normalized_rows

    def test_reference_plans(self):
        """Test all reference plans in eval/cases/."""
        cases_dir = Path('eval/cases/')
        case_files = sorted(cases_dir.glob('*.json'))  # Sort case files for deterministic test order
        for case_file in case_files:
            with self.subTest(case=case_file.stem):
                case_data = self._load_case(case_file)
                input_data = case_data['input_data']
                expected_output = case_data['expected_gold_output']

                # Convert input_data.rows and expected_output.rows into dictionaries using their respective columns
                input_rows = self._rows_to_dict(input_data['rows'], input_data['columns'])
                expected_rows = self._rows_to_dict(expected_output['rows'], expected_output['columns'])

                # Convert reference plan steps to the required format
                steps = [self._convert_step(step) for step in case_data['reference_cleaning_plan']]

                # Execute the plan
                result = self._execute_plan(steps, input_rows)

                # Normalize result and expected_rows to CSV-style strings
                result = self._normalize_rows(result)
                expected_rows = self._normalize_rows(expected_rows)

                # Compare the result with the expected output
                self.assertEqual(result, expected_rows, f"Case {case_file.stem} failed")

if __name__ == '__main__':
    unittest.main()
