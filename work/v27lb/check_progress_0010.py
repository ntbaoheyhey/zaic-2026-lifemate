"""Independently bind actual pilot launches and the completed export receipt."""
import json
from datetime import datetime, timedelta

from collect_pilot_pair import BUS, HERE, JOBS, ROOT, identity, load, now, sha

target = BUS / 'C/v27C-v27lb-b2-b4-progress-0010.json'
assert not target.exists()
rows = []
for panel, job in JOBS.items():
    work, plan, _, claim = identity(job)
    pre = load(work / 'preflight.json')
    inventory = load(work / 'launch/inventory.json')
    submitted = load(work / 'launched.json')
    assert submitted['job'] == job and submitted['account'] == claim['account']
    assert submitted['private_group_shared'] is True
    assert inventory['gpu_verified'] and inventory['kernels']
    assert inventory['gpu_batch_concurrent'] == 2
    expected_busy = [] if panel == 'public' else ['v27lb-soup-g1a-g1b-merge-01']
    assert inventory['inventory_gpu_jobs'] == expected_busy
    reserve = 0 if panel == 'public' else 2
    assert pre['physical_gpu_hour_cap'] == (6.4 if panel == 'public' else 3.0)
    assert inventory['gpu_hours_remaining'] >= pre['physical_gpu_hour_cap'] + reserve + 1
    stamp = datetime.fromisoformat(inventory['observed_at'])
    assert stamp + timedelta(hours=pre['physical_gpu_hour_cap'] + reserve) < datetime.fromisoformat(plan['finish_by'])
    assert claim['gpu_hours_estimate'] == pre['physical_gpu_hour_cap']
    rows.append({'job': job, 'account': claim['account'], 'notebook_version': 1,
                 'inventory_entries': len(inventory['kernels']), 'quota_h': inventory['gpu_hours_remaining'],
                 'reserved_physical_cap_h': pre['physical_gpu_hour_cap'], 'existing_reserved_h': reserve,
                 'inventory_sha256': sha(work / 'launch/inventory.json'),
                 'push_sha256': sha(work / 'launch/push-result.json'),
                 'private_receipt_sha256': sha(work / 'launch/privacy.json')})
export_check = BUS / 'C/v27C-v27lb-g1d-c1440-merge-01-export-metadata.json'
export = load(export_check)
assert export['verdict'] == 'GO' and export['weights_downloaded'] is False
terminal = HERE / 'exports/v27lb-g1d-c1440-merge-01/collected/terminal.json'
assert export['terminal_sha256'] == sha(terminal)
assert load(terminal)['model_body_reads'] is False
budget = (BUS / 'PUBLIC-BUDGET.md').read_text().splitlines()[0]
assert budget == 'Sun left 0 / 12 | Mon left 20 / 20'
assert load(ROOT / 'outputs/public/v26a-g1d-final-public-01.score.json')['public_score'] == 58.14
assert not (BUS / 'LB2A.json').exists()
record = {'time': now().isoformat(), 'verdict': 'GO', 'launches': rows,
          'export_checker_sha256': sha(export_check), 'budget': budget,
          'source_sha256': sha(__file__), 'GPU_model_result_GO': False,
          'scope': 'Actual pilot-pair launch/access/quota bindings and preserved export receipt; no new model/result/ship promotion.'}
target.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({'verdict': 'GO', 'jobs': [r['job'] for r in rows], 'scope': record['scope']}))
