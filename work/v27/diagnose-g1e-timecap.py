"""Recompute finite-checkpoint and cumulative budget evidence, without recovery."""
import argparse
import hashlib
import json
import math
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from lifemate.run_io import atomic_json

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--checker', action='store_true')
args = parser.parse_args()
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
rows, visited = [], set()

def charged(job):
    assert job not in visited
    visited.add(job)
    directory = root / 'outputs/kaggle' / job
    plan = load(directory / 'launch/plan.local.json')
    collection = load(directory / 'collected/collection.json')
    assert collection['job'] == job
    for name, pin in collection['files_sha256'].items():
        path = (directory / 'collected' / name).resolve()
        assert path.is_relative_to((directory / 'collected').resolve()) and sha(path) == pin
    wall = load(directory / 'collected/wall-result.json')
    elapsed = wall['elapsed_seconds']
    assert math.isfinite(elapsed) and elapsed >= 0
    prior_job = (plan.get('resume', {}).get('parent_job')
                 or plan.get('oom_retry', {}).get('job')
                 or plan.get('setup_retry', {}).get('job'))
    prior = charged(prior_job) if prior_job else 0.0
    assert math.isclose(prior, plan['config'].get('charged_seconds', 0), rel_tol=0, abs_tol=0.000001)
    rows.append({'job': job, 'elapsed_seconds': elapsed, 'prior_seconds': prior,
                 'plan_sha256': sha(directory / 'launch/plan.local.json'),
                 'collection_sha256': sha(directory / 'collected/collection.json')})
    return prior + elapsed

job = 'v26a-g1e-final-01'
total = charged(job)
raw = root / 'outputs/kaggle' / job / 'collected'
finished = load(raw / 'fit/training-finished.json')
record = load(raw / 'fit/checkpoints/c00002472/training.json')
resume = load(raw / 'fit/checkpoints/c00002472/resume-receipt.json')
state = finished['state']
assert load(raw / 'collection.json')['remote_status'] == 'ERROR'
assert load(raw / 'wall-result.json')['exit_code'] == 1
assert finished['stop'] == 'segment-time-cap'
assert state['sources_seen'] == 2472 and state['updates'] == state['attempted_updates'] == 618
assert not state['nonfinite_loss'] and not state['nonfinite_gradient'] and state['skips'] == 0
assert {k: v for k, v in state.items() if k != 'training_seconds'} == {k: v for k, v in record['state'].items() if k != 'training_seconds'}
assert resume['next_position'] == {'epoch': 0, 'cursor': 2472, 'sources_seen': 2472}
assert resume['fingerprint'] == state['fingerprint']
assert resume['files_sha256']['training.json'] == sha(raw / 'fit/checkpoints/c00002472/training.json')
remaining = 14 * 3600 - total
assert 0 < remaining < 5400
report = {'time': datetime.now().astimezone().isoformat(), 'job': job,
    'verdict': 'DIAGNOSIS_VERIFIED' if args.checker else 'PRODUCED',
    'scope': 'Finite time-cap checkpoint and original14h budget only; not a recovery launch or final GO.',
    'sources_seen': 2472, 'sources_remaining': 128, 'updates': 618, 'skips': 0,
    'nonfinite': False, 'total_charged_seconds_recomputed': total,
    'remaining_seconds': remaining, 'history': rows,
    'recovery_code_exists': False, 'training_started': False, 'claim_relabelled': False,
    'unchanged_worker_blockers': ['resume_plan rejects nonzero exit',
        'resume admission requires COMPLETE', '4000s in-worker A152 reserve leaves insufficient training time'],
    'separate_checker': args.checker, 'producer_numbers_read': False}
target = (root / 'outputs/handoff/v22/C/v27C-g1e-timecap-diagnosis.json' if args.checker
          else root / 'work/v27/g1e-timecap-diagnosis.json')
assert not target.exists()
atomic_json(target, report)
print(json.dumps({k: report[k] for k in ('verdict', 'sources_remaining', 'remaining_seconds', 'scope')}))
