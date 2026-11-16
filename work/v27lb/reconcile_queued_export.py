"""Reconcile one stale submission-based ETA from a fresh owned QUEUED receipt."""
import copy
from datetime import datetime, timedelta

from launch_export import HERE, ROOT, authenticate, load, metadata, now, sha

# isort: split
from kaggle_claims import edit_claims, observe_remote_status

from lifemate.run_io import atomic_json

job = 'v27lb-soup-g1a-g1b-merge-01'
out = HERE / 'exports' / job / 'queued-eta-reconciliation.json'
assert not out.exists()
api = authenticate(ROOT, 'acc21')
claim_path = ROOT / 'outputs/handoff/kaggle-claims.json'
with edit_claims(claim_path, timeout=30, handoff=str(ROOT / 'outputs/handoff/v22/V27B-NOW.md')) as doc:
    item = next(c for c in doc['claims'] if c['job'] == job)
    before = copy.deepcopy(item)
    assert item['account'] == 'acc21' and item['session'] == 'V27LB'
    assert item['status'] == 'running' and item['notebook_version'] == 1
    assert item['last_remote_status'] == 'QUEUED' and not item.get('first_running_observed_at')
    assert str(api.kernels_status(item['kernel_slug']).status).split('.')[-1] == 'QUEUED'
    with api.build_kaggle_client() as client:
        remote = metadata(client, {'kind': 'kernels', 'ref': item['kernel_slug']})
    assert remote['isPrivate'] and remote['currentVersionNumber'] == 1
    quota = api.quota_view().gpu_quota
    available = (quota.total_time_allowed - quota.time_used - quota.time_reserved).total_seconds() / 3600
    assert available >= 6
    stamp = now()
    assert datetime.fromisoformat(item['expected_end']) < stamp
    pre = load(HERE / 'exports' / job / 'preflight.json')
    assert pre['wall_cap_hours'] == 1 and pre['physical_gpu_hour_cap'] == 2
    observe_remote_status(item, 'QUEUED', at=stamp)
    item.update(gpu_hours_estimate=2, expected_end=(stamp + timedelta(hours=1)).isoformat(),
                finish_by='2026-11-16T18:00:00+07:00',
                expected_end_basis='Fresh QUEUED observation plus unchanged one-hour remote runtime;2physical GPUh reserved',
                prior_submission_expected_end=before['expected_end'])
    atomic_json(out, {'time': stamp.isoformat(), 'job': job, 'account': 'acc21',
        'remote_status': 'QUEUED', 'notebook_version': 1, 'private': True, 'quota_h': available,
        'before': before, 'after': copy.deepcopy(item), 'preflight_sha256': sha(HERE / 'exports' / job / 'preflight.json'),
        'remote_runtime_changed': False, 'claim_helper': 'scripts/kaggle_claims.py', 'pushed': False})
print('Reconciled only acc21 queued export ETA; remote runtime unchanged; fresh launch admission still required.')
