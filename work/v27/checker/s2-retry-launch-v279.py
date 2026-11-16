"""Independently bind one saved notebook push to its checked plan and admission."""
import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path

repo = Path(__file__).resolve().parents[3]
load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
job = 'v27b-s2pre-notebook-p0-02'
launch = repo / 'outputs/kaggle' / job / 'launch'
bus = repo / 'outputs/handoff/v22'
target = bus / 'C/v27C-S2-notebook-retry-launch-v279.json'
assert not target.exists()
plan = load(launch / 'plan.local.json')
review_path = bus / 'C/v27C-S2-notebook-retry-plan-v279.json'
review = load(review_path)
assert review['verdict'] == 'GO' and review['separate_checker']
checked = next(row for row in review['jobs'] if row['job'] == job)
assert sha(launch / 'plan.local.json') == checked['plan_sha256']
assert sha(launch / 'kernel/notebook.ipynb') == checked['notebook_sha256']
metadata = load(launch / 'kernel/kernel-metadata.json')
push = load(launch / 'push-result.json')
attempt = load(launch / 'push-attempt.json')
remote = load(launch / 'remote-metadata-v1.json')
privacy = load(launch / 'privacy.json')
inventory = load(launch / 'inventory.json')
claim = next(row for row in load(repo / 'outputs/handoff/kaggle-claims.json')['claims'] if row['job'] == job)
assert claim['account'] == 'acc14' and claim['session'] == 'V27' and claim['attempt'] == 2
assert claim['account'] in load(bus / 'LANES.json')['lanes']['A']['accounts']
assert claim['notebook_version'] == push['versionNumber'] == remote['currentVersionNumber'] == 1
assert claim['push_binding_GO'] and push['ref'].removeprefix('/code/') == metadata['id'] == claim['kernel_slug']
assert not any(push.get(key) for key in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
assert privacy['private'] and privacy['group_editor_verified'] and remote['isPrivate']
assert remote['enableGpu'] and metadata['is_private'] and metadata['enable_gpu']
assert set(remote['datasetDataSources']) == set(metadata['dataset_sources'])
assert set(remote['kernelDataSources']) == set(metadata['kernel_sources'])
assert inventory['inventory_idle'] and not inventory['inventory_gpu_jobs']
assert inventory['physical_gpu_hours_required_with_reserve'] == plan['physical_gpu_hour_cap'] + 1 == 7
assert inventory['gpu_hours_remaining'] >= 7 and plan['hard_wall_seconds'] == 10800
observed = datetime.fromisoformat(inventory['observed_at'])
submitted = datetime.fromisoformat(attempt['time'])
assert 0 <= (submitted - observed).total_seconds() < 60
assert datetime.fromisoformat(review['time']) < submitted
assert submitted + timedelta(seconds=10800) <= datetime.fromisoformat(claim['finish_by'])
assert attempt['notebook_sha256'] == checked['notebook_sha256']
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
          'scope': 'Saved private notebook version1 push and fresh idle-account quota admission only; no runtime/parity approval.',
          'job': job, 'account': 'acc14', 'notebook_version': 1, 'submitted_at': claim['submitted_at'],
          'quota_at_admission_hours': inventory['gpu_hours_remaining'], 'physical_gpu_hour_cap': 6.0,
          'quota_required_with_reserve': 7.0, 'wall_cap_seconds': 10800,
          'inventory_entries': len(inventory['kernels']), 'private_group_shared': True,
          'plan_review_sha256': sha(review_path),
          'evidence': {name: sha(launch / name) for name in ('plan.local.json', 'kernel/notebook.ipynb',
              'kernel/kernel-metadata.json', 'inventory.json', 'push-attempt.json', 'push-result.json',
              'privacy.json', 'remote-metadata-v1.json')},
          'separate_checker': True, 'runtime_approved': False, 'image_approved': False,
          'script_sha256': sha(Path(__file__))}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({key: report[key] for key in ('verdict', 'job', 'account', 'submitted_at',
                                              'quota_at_admission_hours', 'inventory_entries', 'image_approved')}))
