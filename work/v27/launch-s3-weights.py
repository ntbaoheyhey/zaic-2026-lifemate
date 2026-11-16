"""Launch the separately checked G1d-first export under V27 live admission."""
import ast
import hashlib
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src'),
    str(root / 'outputs/handoff/v22/A/g1/operations-source-v1'), str(root / 'outputs/kaggle/group-sharing-20261105-01')]
from kaggle_claims import edit_claims, live_admission, observe_remote_status
from lifemate.run_io import atomic_json
from share_records import metadata, principals
from v25_collect import authenticate
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = lambda: datetime.now().astimezone()
job, account = 'v27b-g1d-first-merge-01', 'acc4'
work = root / 'outputs/release/v27-s3/weights-preparation-r02'
receipt = load(work / 'preflight.json')
cpath = root / 'outputs/handoff/v22/C/v27C-S3-weight-export-plan.json'
review = load(cpath)
assert review['verdict'] == 'GO' and review['job'] == job
for name, key in [('notebook.ipynb', 'notebook_sha256'), ('plan.local.json', 'plan_sha256'), ('source/release.json', 'source_release_sha256'), ('preflight.json', 'preflight_sha256')]:
    assert sha(work / name) == review[key]
assert shutil.disk_usage(root).free >= 95 * 2**30
launch = root / 'outputs/kaggle' / job / 'launch'
assert not (launch / 'push-attempt.json').exists()
kernel = launch / 'kernel'
kernel.mkdir(parents=True, exist_ok=True)
shutil.copyfile(work / 'notebook.ipynb', kernel / 'notebook.ipynb')
atomic_json(launch / 'preregistration.json', {'time': now().isoformat(), 'job': job, 'session': 'V27',
    'authorization': 'codex-v27-single.md v27.5 V7 S3', 'purpose': 'Export scored G1d-first57.65 exact alpha1 inference weights',
    'checker': str(cpath.relative_to(root)), 'checker_sha256': sha(cpath), 'wall_cap_hours': 1,
    'physical_gpu_hour_cap': 2, 'new_data_upload': False, 'training': False, 'parity_claim': False})
api = authenticate(root, account)
with api.build_kaggle_client() as client:
    req = IntrospectTokenRequest()
    req.token = client.api_token
    identity = client.security.oauth_client.introspect_token(req)
    assert identity.active
    owner = identity.username
    dependencies = []
    for kind, refs in [('datasets', receipt['datasets']), ('kernels', receipt['kernels'])]:
        for ref in refs:
            details = metadata(client, {'kind': kind, 'ref': ref})
            assert details['isPrivate']
            if kind == 'kernels':
                assert details['currentVersionNumber'] == 1
            dependencies.append({'kind': kind, 'ref': ref, 'private': True})
atomic_json(launch / 'dependency-access.json', {'time': now().isoformat(), 'dependencies': dependencies})
meta = {'id': owner + '/zaic26-' + job, 'title': 'ZAIC26 ' + job, 'code_file': 'notebook.ipynb',
    'language': 'python', 'kernel_type': 'notebook', 'is_private': True, 'enable_gpu': True, 'enable_internet': True,
    'dataset_sources': receipt['datasets'], 'kernel_sources': receipt['kernels'], 'competition_sources': []}
atomic_json(kernel / 'kernel-metadata.json', meta)
with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30, handoff=str(root / 'outputs/handoff/v22/V27-NOW.md')) as doc:
    assert not any(c['job'] == job for c in doc['claims'])
    observed = live_admission(api, metadata, doc, 'V27', account, 1.0,
        next_deadline='2026-11-15T21:00:00+07:00', new_kernel=meta['id'],
        concurrency_path=root / 'outputs/handoff/kaggle-concurrency.json')
    stamp = now()
    claim = {'job': job, 'account': account, 'session': 'V27', 'kernel_slug': meta['id'], 'status': 'claimed',
        'claimed_at': stamp.isoformat(), 'expected_end': (stamp + timedelta(hours=1)).isoformat(),
        'gpu_hours_estimate': 1.0, 'quota_at_claim': observed['gpu_hours_remaining'],
        'quota_shared': bool(observed['inventory_gpu_jobs']), 'concurrent_job_ids': observed['inventory_gpu_jobs'],
        'authorization': 'USER-APPROVED v27.5 V7 S3 weights', 'attempt': 1, 'finish_by': '2026-11-15T21:00:00+07:00'}
    doc['claims'].append(claim)
    atomic_json(launch / 'inventory.json', observed)
    atomic_json(launch / 'claim.json', claim)
atomic_json(launch / 'push-attempt.json', {'time': now().isoformat(), 'notebook_sha256': review['notebook_sha256']})
result = api.kernels_push(str(kernel), timeout='3600', acc='NvidiaTeslaT4').to_dict()
atomic_json(launch / 'push-result.json', result)
assert result.get('versionNumber') == 1
assert not any(result.get(k) for k in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
actual = result['ref'].removeprefix('/code/')
assert actual == meta['id']
status = str(api.kernels_status(actual).status).split('.')[-1]
with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30, handoff=str(root / 'outputs/handoff/v22/V27-NOW.md')) as doc:
    claim = next(c for c in doc['claims'] if c['job'] == job)
    claim.update(status='running', notebook_version=1, submitted_at=now().isoformat())
    observe_remote_status(claim, status, at=now())
helper = root / '.worktrees/ship/work/v24b/kaggle_common.py'
node = next(n for n in ast.parse(helper.read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'share')
exec(compile(ast.Module(body=[node], type_ignores=[]), str(helper), 'exec'))
share(api, owner, 'kernels', actual, launch / 'privacy.json')
atomic_json(work / 'launch.json', {'time': now().isoformat(), 'job': job, 'account': account,
    'submitted': True, 'status': status, 'cap_hours': 1, 'new_data_upload': False})
print(json.dumps({'job': job, 'account': account, 'submitted': True, 'status': status, 'cap_hours': 1}))
