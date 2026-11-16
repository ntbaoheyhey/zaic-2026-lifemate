"""Recompute G1e02 setup failure and cumulative budget from immutable evidence."""
import argparse
import hashlib
import json
import math
import sys
from datetime import datetime, timedelta
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from lifemate.run_io import atomic_json

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--checker', action='store_true')
args = parser.parse_args()
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
job = 'v26a-g1e-final-02'
directory = root / 'outputs/kaggle' / job
plan = load(directory / 'launch/plan.local.json')
raw = directory / 'collected'
collection = load(raw / 'collection.json')
assert collection['remote_status'] == 'ERROR' and collection['notebook_version'] == 1
for name, pin in collection['files_sha256'].items():
    path = (raw / name).resolve()
    assert path.is_relative_to(raw) and sha(path) == pin
wall = load(raw / 'wall-result.json')
assert wall['exit_code'] == 1 and wall['hard_budget_seconds'] == plan['hard_wall_seconds'] == 4113
assert wall['finish_by'] == plan['finish_by'] == '2026-11-15T22:00:00+07:00'
logs = list(raw.glob('zaic26-*.log'))
assert len(logs) == 1
events = load(logs[0])
text = ''.join(event['data'] for event in events)
assert 'TimeoutError: Pinned model download exhausted its setup budget' in text
worker = (directory / 'launch/input/v22-worker.py').read_text()
assert 'download_model(plan["model"], base, min(deadline - 1800, time.monotonic() + 900))' in worker
assert wall['effective_budget_seconds'] < 1800
assert not (raw / 'fit').exists() and not (raw / 'input-provenance.json').exists()
metadata = load(directory / 'launch/reconciliation-v277.json')
push = load(directory / 'launch/push-result.json')
assert metadata['binding_GO'] is False
assert metadata['invalid_kernel_sources'] == push['invalidKernelSources']
assert any('v26a-g1e-final-01' in ref for ref in metadata['invalid_kernel_sources'])
history, seen = [], set()
def charged(name):
    assert name not in seen
    seen.add(name)
    d = root / 'outputs/kaggle' / name
    p, c = load(d / 'launch/plan.local.json'), load(d / 'collected/collection.json')
    for rel, pin in c['files_sha256'].items():
        assert sha(d / 'collected' / rel) == pin
    elapsed = load(d / 'collected/wall-result.json')['elapsed_seconds']
    assert math.isfinite(elapsed) and elapsed >= 0
    parent = (p.get('resume', {}).get('parent_job') or p.get('oom_retry', {}).get('job')
              or p.get('setup_retry', {}).get('job'))
    prior = charged(parent) if parent else 0
    assert math.isclose(prior, p['config'].get('charged_seconds', 0), rel_tol=0, abs_tol=0.000001)
    history.append({'job': name, 'elapsed_seconds': elapsed,
                    'plan_sha256': sha(d / 'launch/plan.local.json'),
                    'collection_sha256': sha(d / 'collected/collection.json')})
    return prior + elapsed
total = charged(job)
remaining = 14 * 3600 - total
assert 3900 < remaining < 4000
record = {'time': datetime.now().astimezone().isoformat(), 'job': job,
    'verdict': 'DIAGNOSIS_VERIFIED' if args.checker else 'PRODUCED',
    'final_checkpoint_verdict': 'NO-GO',
    'terminal_exception': 'TimeoutError: Pinned model download exhausted its setup budget',
    'failure_stage': 'Base model setup before training or resume checkpoint loading',
    'wall_elapsed_seconds': wall['elapsed_seconds'],
    'effective_calendar_budget_seconds': wall['effective_budget_seconds'],
    'setup_reserve_seconds': 1800,
    'finish_by': wall['finish_by'],
    'notebook_budget_start_approx': (datetime.fromisoformat(wall['finish_by']) - timedelta(seconds=wall['effective_budget_seconds'])).isoformat(),
    'correction': 'Supersedes the r01 approximate start field, which incorrectly subtracted another40s; all failure and cumulative-budget findings are unchanged.',
    'diagnosis': 'The queued notebook began inside the setup reserve; model download immediately rejected its already-past deadline. Missing failed-source attachment is an independent unresolved binding failure, not the observed exception.',
    'failed_source_attachment_missing': True, 'new_training_checkpoints': 0,
    'total_charged_seconds_recomputed': total, 'remaining_original_14h_seconds': remaining,
    'history': history, 'plan_sha256': sha(directory / 'launch/plan.local.json'),
    'collection_sha256': sha(raw / 'collection.json'),
    'worker_sha256': sha(directory / 'launch/input/v22-worker.py'),
    'source_metadata_sha256': sha(directory / 'launch/reconciliation-v277.json'),
    'retry_performed': False, 'recovery_authorized': False,
    'next_requirement': 'A separately tested transport of exact c2472 optimizer/RNG/cursor and a setup-aware admission inside the remaining original budget; no blind retry.',
    'separate_checker': args.checker, 'producer_numbers_read': False}
target = root / ('outputs/handoff/v22/C/v27C-g1e02-diagnosis-v278-r02.json' if args.checker else 'work/v27/g1e02-diagnosis-v278-r02.json')
assert not target.exists()
atomic_json(target, record)
print(json.dumps({k: record[k] for k in ('job', 'verdict', 'terminal_exception', 'remaining_original_14h_seconds', 'retry_performed')}))
