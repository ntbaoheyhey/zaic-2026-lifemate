"""Independently audit the actual first c720 A152 push, not model results."""
import json
from datetime import datetime, timedelta

from retained_operations import collector, configured
from retained_plan_contract import JOBS

target = collector.BUS / 'C/v27C-v27lb-g1d-c720-a152-launch-actual.json'
assert not target.exists()
with configured():
    work, plan, pre, claim = collector.identity(JOBS['a152'])
local = collector.load(work / 'preflight.json')
inventory = collector.load(work / 'launch/inventory.json')
submitted = collector.load(work / 'launched.json')
assert submitted['job'] == claim['job'] == JOBS['a152']
assert submitted['account'] == claim['account'] == 'acc17'
assert submitted['private_group_shared'] is True
assert inventory['gpu_verified'] and inventory['kernels']
assert inventory['gpu_batch_concurrent'] == 2
assert inventory['inventory_gpu_jobs'] == [] and inventory['inventory_idle'] is True
assert local['physical_gpu_hour_cap'] == claim['gpu_hours_estimate'] == 3.0
assert inventory['gpu_hours_remaining'] >= 4.0
stamp = datetime.fromisoformat(inventory['observed_at'])
assert stamp + timedelta(hours=3) < datetime.fromisoformat(plan['finish_by'])
assert plan['g1_checkpoint']['sources_seen'] == 720
assert plan['g1_checkpoint']['mode'] == 'retained'
assert collector.sha(collector.HERE / 'launch_retained_pair.py') == local['launcher_sha256']
assert collector.sha(collector.HERE / 'launch_pilot_pair_r02.py') == local['inherited_launcher_sha256']
budget = (collector.BUS / 'PUBLIC-BUDGET.md').read_text().splitlines()[0]
assert budget == 'Sun left 0 / 12 | Mon left 20 / 20'
report = {'time': collector.now().isoformat(), 'verdict': 'GO', 'job': claim['job'],
          'account': claim['account'], 'notebook_version': claim['notebook_version'],
          'inventory_entries': len(inventory['kernels']), 'quota_h': inventory['gpu_hours_remaining'],
          'reserved_physical_cap_h': 3.0, 'reserve_h': 1.0,
          'inventory_sha256': collector.sha(work / 'launch/inventory.json'),
          'push_sha256': collector.sha(work / 'launch/push-result.json'),
          'private_receipt_sha256': collector.sha(work / 'launch/privacy.json'),
          'source_sha256': collector.sha(__file__), 'budget': budget, 'GPU_model_result_GO': False,
          'scope': 'Actual first retained c720 A152 launch/private source/full admission only; no model or public approval.'}
collector.atomic_json(target, report)
print(json.dumps({'verdict': 'GO', 'job': claim['job'], 'GPU_model_result_GO': False}))
