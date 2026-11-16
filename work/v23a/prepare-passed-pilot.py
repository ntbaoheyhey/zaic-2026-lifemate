"""Prepare an exact continuation only from a recorded passing pilot."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from lifemate.run_io import atomic_json
from v22_continue import refresh_evaluation_asr
from v22_jobs import digest, seal
from v23_pilot import continue_passed_pilot

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('variant')
parser.add_argument('--account', required=True)
parser.add_argument('--job', required=True)
parser.add_argument('--seconds', type=int)
args = parser.parse_args()
bus = Path('outputs/handoff/v22')
load = lambda path: json.loads(Path(path).read_text())
pilots = load(bus / 'v234-pilot-inputs.json')
source = pilots['arms'][args.variant]
decision = load(bus / 'v234-pilot-verdicts.json')['decisions'][args.variant]
assert decision['status'] == 'COMPLETE' and decision['value'] == 'pass', 'A complete passing pilot is required'
assert decision['job'] == source['job']
parent_path = Path('kaggle/jobs') / source['job'] / 'plan.local.json'
assert digest(parent_path.read_bytes()) == source['control_sha256']
parent = load(parent_path)
claims = load('outputs/handoff/kaggle-claims.json')['claims']
claim = next(c for c in claims if c['job'] == source['job'])
assert claim['session'] in {'V22A', 'V23A'} and claim['status'] in {'done', 'failed'}
assert args.account != 'acc13'
assert not any(c['job'] == args.job for c in claims)
allocation = load(bus / 'v23A-A2-plan.json')
assert args.account not in allocation['eval_pool_accounts'] + allocation['excluded_accounts']
assert args.account not in [r['account'] for r in load(bus / 'A2C.json').get('released_to_C', [])]
arm = args.variant.removeprefix('P-')
if arm == 'F4syn':
    allowed = allocation['F4syn']['candidate_accounts'] + [r['account'] for r in load(bus / 'B2A.json').get('released_to_A', [])]
else:
    allowed = [r['account'] for r in allocation['batch'] if r['arm'] == arm]
assert args.account in allowed
out = Path('kaggle/jobs') / args.job
assert not out.exists(), 'Preserve the existing continuation attempt'
collected = Path('outputs/kaggle') / source['job'] / 'collected'
plan = continue_passed_pilot(parent, collected, args.job, decision)
if args.seconds is not None:
    assert 0 < args.seconds <= plan['hard_wall_seconds']
    plan['hard_wall_seconds'] = args.seconds
if args.account in allocation['B_accounts']:
    released = next(r for r in load(bus / 'B2A.json')['released_to_A'] if r['account'] == args.account)
    available = (datetime.fromisoformat(released['available_until']) - datetime.now().astimezone()).total_seconds() - 15 * 60
    assert arm == 'F4syn' and plan['hard_wall_seconds'] + 10 * 60 < available
stage = Path('work/v23a/passed-pilots')
stage.mkdir(parents=True, exist_ok=True)
selected = load(bus / 'B2A.json')['asr_final']
selected_path = stage / (args.job + '-asr.json')
atomic_json(selected_path, selected)
shared = Path(source['asr_shared_assets'])
plan = refresh_evaluation_asr(plan, selected_path, Path(selected['metadata_path']), shared)
assert plan['config']['pool_pins'] == parent['config']['pool_pins']
assert plan['config']['arm'] == parent['config']['arm']
assert plan['config']['planned_updates'] == parent['config']['planned_updates']
assert plan['resume']['parent_job'] == source['job']
assert plan['config'].get('synth_batch_snapshot') == parent['config'].get('synth_batch_snapshot')
checks = load(bus / 'v234-pilot-readiness.json')
assert checks['full_suite']['passed'] and checks['ruff']['passed']
worker = Path('scripts/v22_worker.py').read_bytes()
assert digest(worker) == checks['source_sha256']['v22_worker.py'] == plan['pins']['scripts/v22_worker.py']
report = seal(plan, worker, out)
report.update(passed=True, exact_pilot_continuation=True, decision=decision, resume=plan['resume'], weights_downloaded=False)
atomic_json(out / 'cpu-preflight.json', report)
path = bus / 'v23A-passed-pilot-inputs.json'
manifest = load(path) if path.exists() else {'session': 'A', 'authority': 'codex-v23-A section8', 'arms': {}}
assert arm not in manifest['arms'], 'Reconcile the existing prepared continuation'
manifest['arms'][arm] = {
    'job': args.job, 'account': args.account, 'status': 'LOCAL_PREPARED',
    'control_sha256': report['plan_sha256'], 'dataset_sources': [],
    'asr_shared_assets': str(shared), 'resume': plan['resume'],
    'pilot_variant': args.variant, 'pilot_resume_job': source['job'],
    'pilot_verdict': 'pass', 'pilot_decision': decision,
    'batch_snapshot': plan['config'].get('synth_batch_snapshot'),
    'hard_wall_seconds': plan['hard_wall_seconds'],
}
atomic_json(path, manifest)
print(json.dumps({'arm': arm, 'job': args.job, 'account': args.account, 'status': 'LOCAL_PREPARED', 'gpu_jobs_launched': 0, 'cap_hours': plan['hard_wall_seconds'] / 3600}))
