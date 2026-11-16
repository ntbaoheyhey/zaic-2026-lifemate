"""Re-derive two private rescue launch bindings and conservative quota admission."""
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

repo = Path(__file__).resolve().parents[3]
load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
bus = repo / 'outputs/handoff/v22'
review_path = bus / 'C/v27C-S2-rescue-plans-v279.json'
review = load(review_path)
assert review['verdict'] == 'GO' and review['separate_checker']
selection = load(repo / 'outputs/release/v26-s2-pre/qualification-rescue-v279/receipt.json')
claims = load(repo / 'outputs/handoff/kaggle-claims.json')['claims']
target = bus / 'C/v27C-S2-rescue-launches-v279.json'
assert not target.exists()
rows = []
for item in selection['replacements']:
    job = item['job']
    launch = repo / 'outputs/kaggle' / job / 'launch'
    plan = load(launch / 'plan.local.json')
    checked = next(row for row in review['jobs'] if row['job'] == job)
    assert sha(launch / 'plan.local.json') == checked['plan_sha256']
    assert sha(launch / 'kernel/notebook.ipynb') == checked['notebook_sha256']
    meta, push, attempt, remote, privacy, inv = [load(launch / name) for name in (
        'kernel/kernel-metadata.json', 'push-result.json', 'push-attempt.json',
        'remote-metadata-v1.json', 'privacy.json', 'inventory.json')]
    claim = next(row for row in claims if row['job'] == job)
    assert claim['account'] == item['account'] and claim['session'] == 'V27' and claim['attempt'] == 2
    assert claim['account'] in load(bus / 'LANES.json')['lanes']['A']['accounts']
    assert claim['notebook_version'] == push['versionNumber'] == remote['currentVersionNumber'] == 1
    assert claim['push_binding_GO'] and push['ref'].removeprefix('/code/') == meta['id'] == claim['kernel_slug']
    assert not any(push.get(key) for key in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
    assert privacy['private'] and privacy['group_editor_verified'] and remote['isPrivate']
    assert remote['enableGpu'] and meta['is_private'] and meta['enable_gpu']
    assert set(remote['datasetDataSources']) == set(meta['dataset_sources']) == set(selection['datasets'])
    assert set(remote['kernelDataSources']) == set(meta['kernel_sources']) == set(selection['kernels'])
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
    rows.append({'job': job, 'account': item['account'], 'submitted_at': claim['submitted_at'],
                 'quota_hours': inv['gpu_hours_remaining'], 'required_physical_hours_with_reserve': reserved + 7,
                 'inventory_entries': len(inv['kernels']), 'prior_live_sessions': len(active),
                 'private_group_shared': True, 'evidence': {name: sha(launch / name) for name in (
                     'plan.local.json', 'kernel/notebook.ipynb', 'inventory.json', 'push-attempt.json',
                     'push-result.json', 'privacy.json', 'remote-metadata-v1.json')}})
access_path = repo / 'work/v27/s2-rescue-access-v279/complete.json'
access = load(access_path)
assert len(access['rows']) == 8 and all(row['private'] and row['version'] == 1 and row['access'] == 'PASS' for row in access['rows'])
source = load(repo / 'outputs/release/v26-s2-pre/qualification-preparation-v278/source/release.json')
for account in ('acc11', 'acc6'):
    assert sha(repo / 'work/v27/s2-rescue-access-v279' / account / 'release/release.json') == source['weights_export_sha256']
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
          'scope': 'Saved launch versions, private access and physical quota admission only; no runtime/parity approval.',
          'jobs': rows, 'plan_review_sha256': sha(review_path), 'access_receipt_sha256': sha(access_path),
          'separate_checker': True, 'original_jobs_preserved': True, 'image_approved': False,
          'script_sha256': sha(Path(__file__))}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'verdict': 'GO', 'jobs': [{k: row[k] for k in ('job', 'account', 'quota_hours', 'required_physical_hours_with_reserve')} for row in rows], 'image_approved': False}))
