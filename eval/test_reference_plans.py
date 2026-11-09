import unittest
import json
from pathlib import Path
from harness.runner import _execute_step

class TestReferencePlans(unittest.TestCase):

    def _convert_step(self, step):
        """Convert step format from {'operation': '...', ...} to {'op': '...', 'args': {...}}."""
        op = step.pop('operation')
        return {'op': op, 'args': step}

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

    def test_reference_plans(self):
        """Test all reference plans in eval/cases/."""
        cases_dir = Path('eval/cases/')
        for case_file in cases_dir.glob('*.json'):
            with self.subTest(case=case_file.stem):
                case_data = self._load_case(case_file)
                input_data = case_data['input_data']
                expected_output = case_data['expected_output']

                # Convert reference plan steps to the required format
                steps = [self._convert_step(step) for step in case_data['reference_plan']]

                # Execute the plan
                result = self._execute_plan(steps, input_data['rows'])

                # Compare the result with the expected output
                self.assertEqual(result, expected_output['rows'], f"Case {case_file.stem} failed")

if __name__ == '__main__':
    unittest.main()
