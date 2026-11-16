"""Independently bind one c720 push, full admission and private mounted inputs."""
import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path

root = Path(__file__).resolve().parents[3]
import sys

sys.path.insert(0, str(root / 'work/v27'))
from c720_export_contract_v279 import BASE, BUS, load, sha

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('job')
job = parser.parse_args().job
prepared = load(BASE / 'qualification-rescue-v28/receipt.json')
item = next(row for row in prepared['jobs'] if row['job'] == job)
target = BUS / 'C' / f'v27C-{job}-launch-v279.json'
assert not target.exists()
review = load(BUS / 'C/v27C-c720-rescue-plans-v28.json')
assert review['verdict'] == 'GO' and review['separate_checker']
checked = next(row for row in review['jobs'] if row['job'] == job)
launch = root / 'outputs/kaggle' / job / 'launch'
plan = load(launch / 'plan.local.json')
assert sha(launch / 'plan.local.json') == checked['plan_sha256']
assert sha(launch / 'kernel/notebook.ipynb') == checked['notebook_sha256']
meta, push, attempt, remote, privacy, inv = [load(launch / name) for name in (
    'kernel/kernel-metadata.json', 'push-result.json', 'push-attempt.json',
    'remote-metadata-v1.json', 'privacy.json', 'inventory.json')]
claims = load(root / 'outputs/handoff/kaggle-claims.json')['claims']
claim = next(row for row in claims if row['job'] == job)
assert claim['account'] == item['account'] and claim['session'] == 'V27' and claim['attempt'] == 1
assert claim['account'] in load(BUS / 'LANES.json')['lanes']['M']['accounts']
assert claim['notebook_version'] == push['versionNumber'] == remote['currentVersionNumber'] == 1
assert claim['push_binding_GO'] and push['ref'].removeprefix('/code/') == meta['id'] == claim['kernel_slug']
assert not any(push.get(key) for key in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
assert privacy['private'] and privacy['group_editor_verified'] and remote['isPrivate']
assert remote['enableGpu'] and meta['is_private'] and meta['enable_gpu']
assert set(remote['datasetDataSources']) == set(meta['dataset_sources']) == set(prepared['datasets'])
assert set(remote['kernelDataSources']) == set(meta['kernel_sources']) == set(prepared['kernels'])
active = [row for row in claims if row['job'] in inv['inventory_gpu_jobs']]
assert len(active) == len(inv['inventory_gpu_jobs']) <= 1
assert all(row['account'] == item['account'] and row['session'] == 'V27' for row in active)
reserved = sum(row.get('physical_gpu_hour_cap', 2 * row['gpu_hours_estimate']) for row in active)
assert inv['existing_full_physical_caps_reserved'] == reserved
assert inv['physical_gpu_hours_required_with_reserve'] == reserved + 7
assert inv['gpu_hours_remaining'] >= reserved + 7
assert inv['gpu_batch_concurrent'] == 2 and plan['physical_gpu_hour_cap'] == 6 and plan['hard_wall_seconds'] == 10800
observed, submitted = datetime.fromisoformat(inv['observed_at']), datetime.fromisoformat(attempt['time'])
assert 0 <= (submitted - observed).total_seconds() < 60
assert datetime.fromisoformat(review['time']) < submitted
assert submitted + timedelta(seconds=10800) <= datetime.fromisoformat(claim['finish_by'])
assert attempt['notebook_sha256'] == checked['notebook_sha256']
access_path = root / 'work/v27/c720-rescue-access-v28/checker' / item['account'] / 'access-check.json'
access = load(access_path)
assert access['verdict'] == 'GO' and access['separate_checker'] and access['account'] == item['account']
assert access['preparation_receipt_sha256'] == sha(BASE / 'qualification-rescue-v28/receipt.json')
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO', 'separate_checker': True,
    'job': job, 'account': item['account'], 'submitted_at': claim['submitted_at'],
    'quota_hours': inv['gpu_hours_remaining'], 'required_physical_hours_with_reserve': reserved + 7,
    'inventory_entries': len(inv['kernels']), 'private_group_shared': True,
    'access_checker_sha256': sha(access_path),
    'evidence': {name: sha(launch / name) for name in ('plan.local.json', 'kernel/notebook.ipynb',
        'inventory.json', 'push-attempt.json', 'push-result.json', 'privacy.json', 'remote-metadata-v1.json')},
    'scope': 'Actual launch/admission/privacy binding only; no runtime, parity or image approval.', 'image_approved': False}
target.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: report[k] for k in ('verdict', 'job', 'account', 'quota_hours', 'required_physical_hours_with_reserve')}))
