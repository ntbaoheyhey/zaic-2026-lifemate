"""Re-derive excluded original P50 diagnostics without changing any selection."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--checker', action='store_true')
args = parser.parse_args()
job = 'v27b-s3-p50-p0-02'
raw = repo / 'outputs/kaggle' / job / 'collected'
load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
rows = lambda path: [json.loads(line) for line in path.read_text().splitlines()]
collection = load(raw / 'collection.json')
assert collection['remote_status'] == 'COMPLETE'
for name, pin in collection['files_sha256'].items():
    assert sha(raw / name) == pin
release = load(raw / 'qualified-release.json')
reference_path = repo / 'work/v27/public/v26a-g1d-first-public-01/public.jsonl'
assert sha(reference_path) == release['reference_public_sha256']
runtime = repo / 'outputs/release/v27-s3/qualification-preparation-v278/source/package/scripts/v22_release_runtime.py'
assert sha(runtime) == release['source_sha256']['package/scripts/v22_release_runtime.py']
reference = rows(reference_path)[:317]
predictions = rows(raw / 'submission.jsonl')
traces = rows(raw / 'submission.traces.jsonl')
assert len(reference) == len(predictions) == len(traces) == 317
registry_path = repo / 'outputs/release/v27-s3/qualification-rescue-v279/receipt.json'
registry = load(registry_path)
assert job not in {item['job'] for item in registry['jobs']}
differences, timeouts = [], []
for expected, actual, trace in zip(reference, predictions, traces, strict=True):
    assert expected['id'] == actual['id'] == trace['id']
    if trace.get('watchdog_fired') or trace.get('timed_out'):
        timeouts.append(actual['id'])
    if expected['tool_calls'] == actual['tool_calls'] and expected['state_hash'] == actual['state_hash']:
        continue
    calls, full = actual['tool_calls'], expected['tool_calls']
    row = {
        'id': actual['id'], 'actual_calls': len(calls), 'reference_calls': len(full),
        'strict_call_prefix': len(calls) < len(full) and calls == full[:len(calls)],
        'state_hash_equal': actual['state_hash'] == expected['state_hash'],
        'stop_reason': trace.get('stop_reason'), 'watchdog_fired': trace.get('watchdog_fired'),
        'actual_calls_complete': trace.get('actual_calls_complete'),
        'state_hash_known': trace.get('state_hash_known'),
        'elapsed_seconds': trace['elapsed_seconds'],
        'model_work_seconds': trace['model_work_seconds'],
        'cleanup_reserve_seconds': trace['cleanup_reserve_seconds'],
    }
    assert row['strict_call_prefix'] and row['state_hash_equal']
    assert row['stop_reason'] == 'hard_timeout' and row['watchdog_fired'] is True
    assert row['actual_calls_complete'] is True and row['state_hash_known'] is True
    assert row['model_work_seconds'] == 48.5 and row['cleanup_reserve_seconds'] == 1.5
    differences.append(row)
assert len(differences) == 1 and len(timeouts) == 2
report = {
    'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'job': job,
    'status': 'DIAGNOSTIC_DIFFERENCE_EXPLAINED_BY_MEASURED_WATCHDOG',
    'collection_sha256': sha(raw / 'collection.json'),
    'reference_sha256': sha(reference_path), 'runtime_source_sha256': sha(runtime),
    'fixed_registry_sha256': sha(registry_path), 'differences': differences,
    'timeouts': timeouts, 'identical': 317 - len(differences),
    'separate_checker': args.checker, 'producer_metrics_read': False,
    'selection_changed': False, 'full_parity_approved': False, 'image_approved': False,
    'scope': 'Excluded original only; no tolerance or result transfers to selected attempt03.',
}
target = repo / ('outputs/handoff/v22/C/v27C-original-s3-p50p0-02-diagnosis-v279.json' if args.checker else 'work/v27/diagnostic-original-s3-p50p0-02-v279.json')
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps(report))
