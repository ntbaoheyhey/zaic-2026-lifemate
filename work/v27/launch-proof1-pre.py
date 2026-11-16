"""Launch the already checked immutable V27 Proof1 notebook on acc19."""
import ast
import copy
import hashlib
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

root = Path.cwd()
sys.path[:0] = [str(root / 'scripts'), str(root / 'src'),
               str(root / 'outputs/handoff/v22/A/g1/operations-source-v1'),
               str(root / 'outputs/kaggle/group-sharing-20261105-01')]
from kaggle_claims import edit_claims, live_admission
from lifemate.run_io import atomic_json
from share_records import metadata, principals
from v25_collect import authenticate
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = lambda: datetime.now().astimezone()
job = 'v27b-proof1-pre-p50-p0-01'
account = 'acc19'
work = root / 'outputs/release/v26-s2-pre/proof1-pre-v27'
receipt = load(work / 'receipt.json')
review = load(root / 'outputs/handoff/v22/C/v27C-Proof1-pre-plan.json')
plan = load(work / (job + '.plan.json'))
assert review['verdict'] == 'GO'
assert sha(work / (job + '.ipynb')) == review['notebook_sha256']
assert sha(work / (job + '.plan.json')) == review['plan_sha256']
assert sha(work / 'proof1/release.json') == review['source_release_sha256']
assert shutil.disk_usage(root).free >= 80 * 2**30
launch = root / 'outputs/kaggle' / job / 'launch'
assert not (launch / 'push-attempt.json').exists()
kernel = launch / 'kernel'
kernel.mkdir(parents=True, exist_ok=True)
shutil.copyfile(work / (job + '.ipynb'), kernel / 'notebook.ipynb')
assert sha(kernel / 'notebook.ipynb') == review['notebook_sha256']
api = authenticate(root, account)
with api.build_kaggle_client() as client:
    req = IntrospectTokenRequest()
    req.token = client.api_token
    identity = client.security.oauth_client.introspect_token(req)
    assert identity.active
    owner = identity.username
    for kind, refs in [('datasets', receipt['datasets']), ('kernels', receipt['kernels'])]:
        for ref in refs:
            details = metadata(client, {'kind': kind, 'ref': ref})
            assert details['isPrivate']
            if kind == 'kernels':
                assert details['currentVersionNumber'] == 1
meta = {'id': owner + '/zaic26-' + job, 'title': 'ZAIC26 ' + job,
        'code_file': 'notebook.ipynb', 'language': 'python', 'kernel_type': 'notebook',
        'is_private': True, 'enable_gpu': True, 'enable_internet': True,
        'dataset_sources': receipt['datasets'], 'competition_sources': [],
        'kernel_sources': receipt['kernels']}
atomic_json(kernel / 'kernel-metadata.json', meta)
with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30,
                 handoff=str(root / 'outputs/handoff/v22/V27-NOW.md')) as doc:
    assert not any(c['job'] == job for c in doc['claims'])
    evidence = live_admission(api, metadata, doc, 'V27', account, 3.0,
        next_deadline='2026-11-15T21:00:00+07:00', new_kernel=meta['id'],
        concurrency_path=root / 'outputs/handoff/kaggle-concurrency.json')
    stamp = now()
    claim = {'job': job, 'session': 'V27', 'account': account,
        'kernel_slug': meta['id'], 'status': 'claimed',
        'claimed_at': stamp.isoformat(),
        'expected_end': (stamp + timedelta(hours=3)).isoformat(),
        'gpu_hours_estimate': 3.0, 'quota_at_claim': evidence['gpu_hours_remaining'],
        'quota_shared': bool(evidence['inventory_gpu_jobs']),
        'concurrent_job_ids': evidence['inventory_gpu_jobs'],
        'authorization': 'USER-APPROVED v27 V1 Proof-1-pre', 'attempt': 1,
        'finish_by': '2026-11-15T21:00:00+07:00'}
    doc['claims'].append(claim)
    atomic_json(launch / 'inventory.json', evidence)
    atomic_json(launch / 'claim.json', claim)
atomic_json(launch / 'push-attempt.json', {'time': now().isoformat(),
    'notebook_sha256': review['notebook_sha256']})
result = api.kernels_push(str(kernel), timeout='10800', acc='NvidiaTeslaT4').to_dict()
atomic_json(launch / 'push-result.json', result)
assert result.get('versionNumber') == 1
assert not any(result.get(k) for k in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
actual = result['ref'].removeprefix('/code/')
assert actual == meta['id']
with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30,
                 handoff=str(root / 'outputs/handoff/v22/V27-NOW.md')) as doc:
    claim = next(c for c in doc['claims'] if c['job'] == job)
    claim.update(status='running', notebook_version=1, submitted_at=now().isoformat(),
        next_status_after=(now() + timedelta(minutes=15)).isoformat())
# Reuse the reviewed B helper's sharing function only; its obsolete lane launcher
# and account allocation rules are not imported or executed.
helper = root / '.worktrees/ship/work/v24b/kaggle_common.py'
tree = ast.parse(helper.read_text())
node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'share')
exec(compile(ast.Module(body=[node], type_ignores=[]), str(helper), 'exec'))
share(api, owner, 'kernels', actual, launch / 'privacy.json')
with api.build_kaggle_client() as client:
    details = metadata(client, {'kind': 'kernels', 'ref': actual})
assert details['isPrivate'] and details['enableGpu']
assert set(details['datasetDataSources']) == set(meta['dataset_sources'])
assert set(details['kernelDataSources']) == set(meta['kernel_sources'])
atomic_json(work / 'launch.json', {'time': now().isoformat(), 'job': job,
    'account': account, 'submitted': True, 'cap_hours': 3.0,
    'notebook_sha256': review['notebook_sha256'], 'new_data_upload': False})
print(json.dumps({'job': job, 'account': account, 'submitted': True,
    'cap_hours': 3.0, 'private_group_shared': True}))
