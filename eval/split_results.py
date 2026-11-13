import os
import json
from datetime import datetime, timezone

def read_json(file_path):
    with open(file_path, 'r') as file:
        return json.load(file)

def write_json(file_path, data):
    with open(file_path, 'w') as file:
        json.dump(data, file, indent=4)

def extract_start_end_times(trace_events):
    if not trace_events:
        return None, None

    start_time = min(event['timestamp'] for event in trace_events)
    end_time = max(event['timestamp'] for event in trace_events)

    return datetime.fromtimestamp(start_time, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), \
           datetime.fromtimestamp(end_time, tz=timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

def extract_model_calls(trace_events):
    return sum(1 for event in trace_events if event['event'] in ['planning', 'replan'])

def main():
    scores_file_path = os.path.join('eval', 'results', 'scores', 'results.json')
    scores = read_json(scores_file_path)

    output_dir = os.path.join('eval', 'results')
    trace_dir = 'traces'
    output_csv_dir = os.path.join(output_dir, 'out')

    files_written = 0

    for case_id, modes in scores.items():
        for mode, runs in modes.items():
            for run_id, score in runs.items():
                trace_path = os.path.join(trace_dir, f"{run_id}.jsonl")
                output_csv_path = os.path.join(output_csv_dir, run_id, 'output.csv')

                trace_events = []
                with open(trace_path, 'r') as trace_file:
                    for line in trace_file:
                        if line.strip():  # Skip blank lines
                            trace_events.append(json.loads(line))

                start_time, end_time = extract_start_end_times(trace_events)
                model_calls = extract_model_calls(trace_events)

                result_data = {
                    'run_id': run_id,
                    'case_id': case_id,
                    'variant': mode,
                    'trace_path': trace_path,
                    'output_path': output_csv_path,
                    'score': score,
                    'start_time': start_time,
                    'end_time': end_time,
                    'model_calls': model_calls
                }

                result_file_path = os.path.join(output_dir, f"{run_id}.json")
                write_json(result_file_path, result_data)

                files_written += 1

    print(f"Wrote {files_written} files.")

if __name__ == "__main__":
    main()
