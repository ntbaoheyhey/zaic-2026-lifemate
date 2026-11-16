"""Diagnose the fixed S3 selection from all raw logs and traces without changing it."""
import argparse
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(repo / '.worktrees/ship/scripts'), str(repo / '.worktrees/ship/src')]
from v24_release_parity import p30_comparison, same_prediction

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--checker', action='store_true')
args = parser.parse_args()
load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
rows = lambda path: [json.loads(line) for line in path.read_text().splitlines()]
release_dir = repo / 'outputs/release/v27-g1d-c720'
registry_path = release_dir / 'qualification-v279/receipt.json'
registry = load(registry_path)
source = release_dir / 'qualification-v279/source'
release = load(source / 'release.json')
reference_path = repo / 'outputs/public/v27.9-mon/15-g1d-c720.jsonl'
assert sha(reference_path) == release['reference_public_sha256']
reference = rows(reference_path)
panels, traces, bindings, log_review = {}, {}, {}, {}
for item in registry['jobs']:
    job = item['job']
    raw = repo / 'outputs/kaggle' / job / 'collected'
    collection = load(raw / 'collection.json')
    assert collection['remote_status'] == 'COMPLETE'
    for name, pin in collection['files_sha256'].items():
        assert sha(raw / name) == pin
    assert sha(raw / 'qualified-release.json') == sha(source / 'release.json')
    assert load(raw / 'wall-result.json')['exit_code'] == 0
    path = raw / ('result/jupyter_submission.jsonl' if item['mode'] == 'notebook' else 'submission.jsonl')
    key = item['mode'], item['shard']
    panels[key], traces[key] = rows(path), rows(path.with_suffix('.traces.jsonl'))
    assert len(panels[key]) == len(traces[key]) == 317
    assert [r['id'] for r in panels[key]] == [t['id'] for t in traces[key]]
    bindings[job] = {'collection_sha256': sha(raw / 'collection.json'),
                     'prediction_sha256': sha(path), 'traces_sha256': sha(path.with_suffix('.traces.jsonl'))}
    logs = {}
    for name in ('install.log', 'predict.log'):
        path = raw / name
        if not path.exists():
            continue
        lines = path.read_text().splitlines()
        events, other = [], []
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                other.append(line)
            else:
                if isinstance(event, dict):
                    events.append(event)
                else:
                    other.append(line)
        logs[name] = {'sha256': sha(path), 'all_lines_read': len(lines),
                      'json_event_count': len(events), 'non_json_unique_lines': list(dict.fromkeys(other)),
                      'event_keys': dict(Counter(k for e in events for k in e)),
                      'errors_and_restarts': [e for e in events if any(k in e for k in
                          ('model_start_error', 'sample_error', 'environment_error', 'worker_restart'))]}
    log_review[job] = logs

def evidence(expected, actual, trace):
    calls, full = actual['tool_calls'], expected['tool_calls']
    selected = {key: trace.get(key) for key in ('stop_reason', 'watchdog_fired', 'timed_out',
        'execution_error', 'actual_calls_complete', 'state_hash_known', 'elapsed_seconds',
        'model_work_seconds', 'cleanup_reserve_seconds', 'soft_deadline_reached')}
    selected.update(id=actual['id'], actual_calls=len(calls), reference_calls=len(full),
                    strict_call_prefix=len(calls) < len(full) and calls == full[:len(calls)],
                    state_hash_equal=actual['state_hash'] == expected['state_hash'],
                    not_executed=[event.get('not_executed') for event in trace.get('trace', [])
                                  if isinstance(event, dict) and event.get('not_executed')])
    return selected

p50 = panels['p50', 0] + panels['p50', 1]
p50_traces = traces['p50', 0] + traces['p50', 1]
p30 = panels['p30', 0] + panels['p30', 1]
p30_traces = traces['p30', 0] + traces['p30', 1]
assert len(reference) == 634
p50_differences = [evidence(ref, row, trace) for ref, row, trace in
    zip(reference, p50, p50_traces, strict=True) if not same_prediction(ref, row)]
p30_report = p30_comparison(p50, p30, traces=p30_traces)
p30_unexpected = []
for diff in p30_report['unexpected']:
    index = diff['index']
    p30_unexpected.append({**diff, 'P30_equals_scored_reference': same_prediction(reference[index], p30[index]),
        'P50_equals_scored_reference': same_prediction(reference[index], p50[index]),
        'P50_evidence': evidence(reference[index], p50[index], p50_traces[index]),
        'P30_evidence': evidence(reference[index], p30[index], p30_traces[index])})
notebook = panels['notebook', 0]
notebook_traces = traces['notebook', 0]
watchdog = {trace['watchdog_seconds'] for trace in notebook_traces}
assert len(watchdog) == 1 and next(iter(watchdog)) in (30, 50)
mode = 'p30' if watchdog == {30} else 'p50'
notebook_differences = []
for expected, actual, cli_trace, nb_trace in zip(panels[mode, 0], notebook, traces[mode, 0], notebook_traces, strict=True):
    if not same_prediction(expected, actual):
        notebook_differences.append({'id': actual['id'],
            'notebook_vs_cli': evidence(expected, actual, nb_trace),
            'cli_trace': cli_trace, 'notebook_trace': nb_trace})
runtime = source / 'package/scripts/v22_release_runtime.py'
assert sha(runtime) == release['source_sha256']['package/scripts/v22_release_runtime.py']
report = {'time': datetime.now().astimezone().isoformat(), 'status': 'DIAGNOSTIC_ONLY_NO_GO_UNCHANGED',
    'fixed_registry_sha256': sha(registry_path), 'qualified_release_sha256': sha(source / 'release.json'),
    'reference_sha256': sha(reference_path), 'runtime_sha256': sha(runtime), 'raw_bindings': bindings,
    'p50_identical': 634 - len(p50_differences), 'p50_differences': p50_differences,
    'p50_difference_reasons': dict(Counter(row['stop_reason'] for row in p50_differences)),
    'p50_timeouts': [row['id'] for row in p50_traces if row.get('watchdog_fired') or row.get('timed_out')],
    'p30_unexpected': p30_unexpected, 'p30_production_issues': p30_report['production_evidence_issues'],
    'p30_unexpected_equals_reference': sum(row['P30_equals_scored_reference'] for row in p30_unexpected),
    'notebook_cli_mode': mode, 'notebook_differences': notebook_differences,
    'v28_p50_permitted_prefix_count': sum(r['strict_call_prefix'] and r['stop_reason']=='hard_timeout' and r['watchdog_fired'] is True for r in p50_differences),
    'v28_p50_identity_pass': len(p50_differences)<=3 and all(r['strict_call_prefix'] and r['stop_reason']=='hard_timeout' and r['watchdog_fired'] is True for r in p50_differences),
    'v28_notebook_identity_pass': not notebook_differences,
    'v28_p30_pass': p30_report['production_evidence_pass'],
    'full_log_review': log_review, 'separate_checker': args.checker, 'producer_metrics_read': False,
    'selection_changed': False, 'source_changed': False, 'full_parity_approved': False, 'image_approved': False}
target = repo / ('outputs/handoff/v22/C/v27C-c720-diagnosis-v28.json' if args.checker
                 else 'work/v27/diagnostic-c720-v28.json')
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({key:report[key] for key in ('status','p50_identical','p50_difference_reasons','p50_timeouts','p30_unexpected_equals_reference','p30_production_issues','notebook_cli_mode','v28_p50_permitted_prefix_count','v28_p50_identity_pass','v28_notebook_identity_pass','v28_p30_pass')}))
print(json.dumps({'p30_unexpected':len(p30_unexpected),'notebook_differences':len(notebook_differences)}))
