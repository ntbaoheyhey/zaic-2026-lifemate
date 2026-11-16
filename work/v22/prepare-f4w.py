"""Prepare the v23 W-PM-noise F4 arm after the cross-fit pool is READY."""
import base64
import copy
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from v22_assets import expand_assets
from v22_jobs import seal
from v22_training import epoch_rows, load_arm, planned_updates, sha
from lifemate.run_io import atomic_json

load = lambda path: json.loads(Path(path).read_text())
bus = Path('outputs/handoff/v22')
wpm = load(bus / 'B2A.json').get('crossfit_transcripts_wpm', {})
if wpm.get('status') != 'READY':
    print(json.dumps({'arm': 'F4w', 'status': 'NOT_READY', 'gpu_jobs_launched': 0}))
    raise SystemExit(0)
data = load(bus / 'datasets.json')
assert data['asr']['name'] == 'W-PM-crossfit'
assert list(data['asr']['files'].values()) == [wpm['transcripts_sha256']]
manifest = load(bus / 'A7-inputs.json')
if 'F4w' in manifest['arms']:
    record = manifest['arms']['F4w']
    plan = load(Path('kaggle/jobs') / record['job'] / 'plan.local.json')
    assert plan['config']['pool_pins']['NOISY_ALL'] == data['pools']['NOISY_ALL']['training_sha256']
    print(json.dumps({'arm': 'F4w', 'status': record['status'], 'already_prepared': True}))
    raise SystemExit(0)
prior = manifest['arms']['F4-lr-half']
parent = Path('kaggle/jobs') / prior['job']
plan = copy.deepcopy(load(parent / 'plan.local.json'))
assert sha(parent / 'plan.local.json') == prior['control_sha256']
assert plan['config']['pool_pins']['NOISY_ALL'] == data['pools']['NOISY_ALL']['training_sha256']
assert plan['config']['noisy_pool_provenance']['name'] == 'W-PM-crossfit'
recipe = load_arm('.worktrees/train/configs/v22-arms.json', 'F4w')
assert recipe['seed'] == 3 and recipe['learning_rate'] == 2.5e-5 and recipe['time_cap_hours'] == 22
assert recipe['datasets'] == load_arm('.worktrees/train/configs/v22-arms.json', 'F4')['datasets']
plan['job'] = 'v23a-f4w-seg01'
plan['config'].update(job=plan['job'], arm_name='F4w', arm=recipe)
# This is a fresh arm: the inherited input-refresh receipt is provenance, not a resume.
assert not plan.get('resume')
plan['config'].pop('noisy_pool_transition', None)
plan['config'].pop('epoch_order_override', None)
shared = Path(prior.get('asr_shared_assets', manifest['shared_assets']))
expanded = expand_assets(plan, shared)
pools = {name: [json.loads(line) for line in base64.b64decode(expanded['files']['pools/' + name + '.jsonl']).splitlines()] for name in recipe['datasets']}
excluded = set(plan['config']['excluded_ancestry'])
plan['config']['planned_updates'] = planned_updates(recipe, pools, excluded)
rows = epoch_rows(recipe, pools, 0, excluded)
output = Path('kaggle/jobs') / plan['job']
pre = seal(plan, base64.b64decode(plan['files']['scripts/v22_worker.py']), output)
cpu = load(parent / 'cpu-preflight.json')
cpu.update(pre, passed=True, training_rows_per_epoch=len(rows), training_pool_pins=plan['config']['pool_pins'], extra_arm_authorization='USER-APPROVED v23-A', same_frozen_training_code=True, training_noise='W-PM-crossfit')
cpu.pop('noisy_pool_transition', None)
atomic_json(output / 'cpu-preflight.json', cpu)
record = copy.deepcopy(prior)
for key in ('dataset_sources', 'kernel_sources', 'noisy_pool_transition', 'conditional_on_spare_account_after_primary_batch'):
    record.pop(key, None)
record.update(job=plan['job'], account='acc8', status='WPM_NOISE_LOCAL', preflight=str(output / 'cpu-preflight.json'), control_sha256=pre['plan_sha256'], planned_updates=plan['config']['planned_updates'], extra_arm_authorization='USER-APPROVED v23-A', training_noise='W-PM-crossfit', asr_shared_assets=str(shared))
manifest['arms']['F4w'] = record
manifest['launch_order'] = ['F4', 'D4', 'F3', 'D3', 'F5', 'F4s', 'D1', 'D2', 'D5', 'D4i', 'F4w', 'F4-lr-half']
manifest['updated_at'] = datetime.now().astimezone().isoformat()
atomic_json(bus / 'A7-inputs.json', manifest)
print(json.dumps({'arm': 'F4w', 'status': 'CPU_PREPARED', 'seed': 3, 'rows_per_epoch': len(rows), 'planned_updates': plan['config']['planned_updates'], 'gpu_jobs_launched': 0}))
