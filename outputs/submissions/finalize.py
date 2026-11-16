"""One-shot local artifact finalization; never rerun inference or replay calls."""
import hashlib
import json
import math
import os
import statistics
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path.cwd() / 'scripts'))
from autopilot_state import now
from launch_job import active
from make_submission import make_submission
from submission_format import public_inputs, read_rows
from validate_submission import validate
from lifemate.run_io import atomic_json


def digest(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def finalize(run):
    folder = Path('outputs/submissions') / run
    prediction = folder / 'predictions.jsonl'
    trace_path = folder / 'predictions.traces.jsonl'
    meta_path = folder / 'predictions.run.json'
    output = folder / 'submission.jsonl'
    summary_path = folder / 'summary.json'
    if output.exists() or summary_path.exists():
        raise ValueError('Final artifact exists; verify it, never overwrite it')
    state = json.loads(Path('outputs/autopilot-state.json').read_text())
    if any(j['id'] == run and active(j) for j in state.get('running_jobs', [])):
        raise ValueError('Inference is still active')
    meta = json.loads(meta_path.read_text())
    if meta.get('status') != 'complete':
        raise ValueError('Run is not complete; preserve interrupted calls for review')
    root = Path(os.environ['LIFEMATE_DATA_ROOT'])
    ids, _, _ = public_inputs(root)
    pred, traces = read_rows(prediction), read_rows(trace_path)
    if [p['id'] for p in pred] != ids or [t['id'] for t in traces] != ids:
        raise ValueError('Final predictions and traces must cover all public IDs in order')
    if digest(root / 'public_test/public_test.jsonl') != meta['dataset_sha256']:
        raise ValueError('Public dataset changed')
    pins = state['public_submission']
    source = Path(pins['source']) / 'lifemate'
    if {p.name: digest(p) for p in source.glob('*.py')} != meta['source_sha256']:
        raise ValueError('Frozen inference source changed')
    for name, sha in pins['public_runtime_metadata_sha256'].items():
        if digest(root / name) != sha:
            raise ValueError('Public runtime/catalog metadata changed')
    if digest(root / 'public_test/sample_submission.jsonl') != pins['submission_sample_sha256']:
        raise ValueError('Official submission sample changed')
    for name in ('description.txt', 'description.vi.txt'):
        description = (folder / name).read_text(encoding='utf-8')
        if not description.endswith('\n') or len(description.rstrip('\n')) > 800:
            raise ValueError('Description exceeds the character limit or lacks final LF')
    converted = make_submission(prediction, output, root)
    validator = validate(output, root, traces=trace_path)
    times = sorted(t['elapsed_seconds'] for t in traces)
    timed = [(p, t) for p, t in zip(pred, traces, strict=True) if t['timed_out']]
    meta['postrun_artifact_provenance'] = {
        key: pins[key] for key in ('model_artifact_provenance', 'public_runtime_metadata_sha256', 'submission_sample_sha256')
    }
    atomic_json(meta_path, meta)
    summary = {
        'id': run, 'created_at': now(), 'status': 'validated',
        'configuration': 'C1+L3+E5' if meta['config']['controller'] == 'native' else 'baseline',
        'config': meta['config'], 'commit': meta['commit'],
        'source_commit': pins['source_commit'], 'source_snapshot': pins['source'],
        'source_sha256': meta['source_sha256'], 'working_tree_dirty_at_launch': meta['working_tree_dirty'],
        'model_artifact_provenance': pins['model_artifact_provenance'],
        'declared_total_parameters': meta['models']['declared_parameters'],
        'samples': len(pred), 'timeouts': len(timed),
        'empty_calls': validator['empty_calls'], 'do_nothing_fills': converted['do_nothing_fills'],
        'execution_errors': sum(bool(t.get('execution_error')) for t in traces),
        'timeouts_with_actual_calls': sum(bool(p['tool_calls']) for p, t in timed),
        'timeouts_without_calls': sum(not p['tool_calls'] for p, t in timed),
        'actual_calls_in_timeout_samples': sum(len(p['tool_calls']) for p, t in timed),
        'p50_seconds': statistics.median(times), 'p95_seconds': times[math.ceil(.95 * len(times)) - 1],
        'max_seconds': max(times), 'percentile_method': 'median P50; nearest-rank P95',
        'wall_seconds': (datetime.fromisoformat(meta['completed_at']) - datetime.fromisoformat(meta['created_at'])).total_seconds(),
        'timing_scope': 'M3 MLX live current/history ASR plus agent; cooperative 30-second budget; model load excluded from per-sample latency',
        'validator': validator, 'submission_sha256': converted['sha256'],
        'artifact_sha256': {name: digest(folder / name) for name in ('submission.jsonl', 'predictions.jsonl', 'predictions.traces.jsonl', 'predictions.run.json', 'description.txt', 'description.vi.txt')},
        'run_json': str(meta_path), 'submission': str(output), 'public_score': None,
        'note': 'No public labels, quality evaluation, per-sample tuning, replay, or external inference APIs. Actual calls and final state hashes are preserved.'
    }
    atomic_json(summary_path, summary)
    print(json.dumps({k: summary[k] for k in ('id', 'samples', 'timeouts', 'empty_calls', 'do_nothing_fills', 'execution_errors', 'p50_seconds', 'p95_seconds', 'validator', 'submission_sha256')}))


if __name__ == '__main__':
    if len(sys.argv) != 2 or sys.argv[1] not in {'pub-c1-01', 'pub-baseline-01'}:
        raise SystemExit('Choose exactly one registered public submission run')
    finalize(sys.argv[1])
