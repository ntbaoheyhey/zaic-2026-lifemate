"""Seal an exact continuation of a passed 09:30 pilot without launching it."""
import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from lifemate.run_io import atomic_json
from v22_continue import refresh_evaluation_asr
from v22_jobs import digest, seal
from v23_pilot import continue_passed_pilot

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('variant', choices=['P-F5syn', 'P-D1-seed2', 'P-D5-seed2'])
p.add_argument('--job', required=True)
args = p.parse_args()
assert re.fullmatch(r'v23a-[a-z0-9-]+', args.job)
bus = Path('outputs/handoff/v22')
load = lambda path: json.loads(Path(path).read_text())
source = load(bus / 'v23A-idle-pilot-inputs.json')['arms'][args.variant]
decision = load(bus / 'v23A-idle-pilot-verdicts.json')['decisions'][args.variant]
assert decision['status'] == 'COMPLETE' and decision['value'] == 'pass', 'Complete passing pilot required'
assert decision['job'] == source['job']
parent_path = Path('outputs/kaggle') / source['job'] / 'launch/plan.local.json'
assert digest(parent_path.read_bytes()) == source['control_sha256']
parent = load(parent_path)
arm = args.variant.removeprefix('P-')
account = {'F5syn': 'acc8', 'D1-seed2': 'acc9', 'D5-seed2': 'acc18'}[arm]
claims = load('outputs/handoff/kaggle-claims.json')['claims']
claim = next(c for c in claims if c['job'] == source['job'])
assert claim['session'] == 'V23A' and claim['status'] == 'done' and claim['last_remote_status'] == 'COMPLETE'
assert not any(c['job'] == args.job for c in claims)
assert not any(c['account'] == account and c['status'] in {'claimed', 'running', 'reserved', 'unavailable'} for c in claims)
assert account not in {a for pair in load(bus / 'v23A-A3-public-plan.json')['eval_pairs'] for a in pair}
assert account not in [r['account'] for r in load(bus / 'A2C.json').get('released_to_C', []) if r.get('status') != 'RECLAIMED']
collected = Path('outputs/kaggle') / source['job'] / 'collected'
receipt = load(collected / 'collection.json')
assert receipt['weights_downloaded'] is False
assert receipt['job'] == source['job'] and receipt['remote_status'] == 'COMPLETE'
for name, pin in receipt['files_sha256'].items():
    assert digest((collected / name).read_bytes()) == pin
plan = continue_passed_pilot(parent, collected, args.job, decision)
if account == 'acc18':
    released = next(r for r in load(bus / 'B2A.json')['released_to_A'] if r['account'] == account)
    assert released['status'] == 'AVAILABLE_TO_A'
    assert datetime.now().astimezone() + timedelta(seconds=plan['hard_wall_seconds'], minutes=25) < datetime.fromisoformat(released['available_until'])
out = Path('kaggle/jobs') / args.job
assert not out.exists() and not (Path('outputs/kaggle') / args.job).exists()
manifest_path = bus / 'v23A-idle-continuation-inputs.json'
manifest = load(manifest_path) if manifest_path.exists() else {'session': 'A', 'authority': 'codex-v23-A Current state 09:30 and section8', 'arms': {}}
assert arm not in manifest['arms'], 'Preserve the existing continuation'
selected = load(bus / 'B2A.json')['asr_final']
stage = Path('work/v23a/idle-continuations')
stage.mkdir(parents=True, exist_ok=True)
selected_path = stage / (args.job + '-asr.json')
atomic_json(selected_path, selected)
shared = Path(source['asr_shared_assets'])
plan = refresh_evaluation_asr(plan, selected_path, Path(selected['metadata_path']), shared)
for field in ['arm', 'pool_pins', 'planned_updates', 'synth_batch_snapshot']:
    assert plan['config'].get(field) == parent['config'].get(field)
assert plan['resume']['parent_job'] == source['job']
checks = load(bus / 'v234-pilot-readiness.json')
assert checks['full_suite']['passed'] and checks['ruff']['passed']
worker = Path('scripts/v22_worker.py').read_bytes()
assert digest(worker) == checks['source_sha256']['v22_worker.py'] == plan['pins']['scripts/v22_worker.py']
report = seal(plan, worker, out)
report.update(passed=True, exact_pilot_continuation=True, decision=decision, resume=plan['resume'], weights_downloaded=False)
atomic_json(out / 'cpu-preflight.json', report)
manifest['arms'][arm] = {
    'job': args.job, 'account': account, 'status': 'LOCAL_PREPARED',
    'control_sha256': report['plan_sha256'], 'dataset_sources': [],
    'asr_shared_assets': str(shared), 'resume': plan['resume'],
    'pilot_variant': args.variant, 'pilot_resume_job': source['job'],
    'pilot_verdict': 'pass', 'pilot_decision': decision,
    'parent_plan_sha256': source['control_sha256'],
    'batch_snapshot': plan['config'].get('synth_batch_snapshot'),
    'hard_wall_seconds': plan['hard_wall_seconds'],
}
atomic_json(manifest_path, manifest)
print(json.dumps({'arm': arm, 'job': args.job, 'status': 'LOCAL_PREPARED', 'gpu_jobs_launched': 0, 'cap_hours': plan['hard_wall_seconds'] / 3600}))
