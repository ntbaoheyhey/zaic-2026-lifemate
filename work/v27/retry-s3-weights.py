"""One diagnosed SaveKernel retry after exact-owner absence reconciliation."""
import ast
import copy
import hashlib
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / p) for p in ('scripts', 'src',
    'outputs/handoff/v22/A/g1/operations-source-v1',
    'outputs/kaggle/group-sharing-20261105-01')]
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
launch = root / 'outputs/kaggle' / job / 'launch'
work = root / 'outputs/release/v27-s3/weights-preparation-r02'
reconciliation = load(launch / 'push-reconciliation.json')
assert reconciliation['absent'] is True and reconciliation['authenticated_exact_owner'] is True
assert reconciliation['mutation_retried'] is False
assert not (launch / 'push-result.json').exists()
assert not (launch / 'push-attempt-r02.json').exists()
review_path = root / 'outputs/handoff/v22/C/v27C-S3-weight-export-plan.json'
review = load(review_path)
assert review['verdict'] == 'GO' and review['job'] == job
for name, key in [('notebook.ipynb', 'notebook_sha256'), ('plan.local.json', 'plan_sha256'),
                  ('source/release.json', 'source_release_sha256'), ('preflight.json', 'preflight_sha256')]:
    assert sha(work / name) == review[key]
assert sha(launch / 'kernel/notebook.ipynb') == review['notebook_sha256']
assert shutil.disk_usage(root).free >= 95 * 2**30
meta = load(launch / 'kernel/kernel-metadata.json')
assert meta['is_private'] and meta['enable_gpu']
api = authenticate(root, account)
with api.build_kaggle_client() as client:
    request = IntrospectTokenRequest()
    request.token = client.api_token
    identity = client.security.oauth_client.introspect_token(request)
    assert identity.active and identity.username == meta['id'].split('/')[0]
    for kind, refs in [('datasets', meta['dataset_sources']), ('kernels', meta['kernel_sources'])]:
        for ref in refs:
            detail = metadata(client, {'kind': kind, 'ref': ref})
            assert detail['isPrivate']
            if kind == 'kernels':
                assert detail['currentVersionNumber'] == 1
with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30,
                 handoff=str(root / 'outputs/handoff/v22/V27-NOW.md')) as document:
    claim = next(c for c in document['claims'] if c['job'] == job)
    assert claim['account'] == account and claim['session'] == 'V27' and claim['status'] == 'claimed'
    assert claim['attempt'] == 1 and claim['kernel_slug'] == meta['id']
    probe = copy.deepcopy(document)
    probe['claims'] = [c for c in probe['claims'] if c['job'] != job]
    inventory = live_admission(api, metadata, probe, 'V27', account, 1.0,
        next_deadline='2026-11-15T21:00:00+07:00', new_kernel=meta['id'],
        concurrency_path=root / 'outputs/handoff/kaggle-concurrency.json')
    assert all(row['ref'] != meta['id'] for row in inventory['kernels'])
    atomic_json(launch / 'retry-r02-prior-claim.json', claim)
    atomic_json(launch / 'inventory-r02.json', inventory)
    claim.update(attempt=2, retry_admitted_at=now().isoformat(),
        expected_end=(now() + timedelta(hours=1)).isoformat(),
        quota_at_retry=inventory['gpu_hours_remaining'],
        retry_reason='TLS handshake failed before HTTP response; exact-owner complete inventories prove absence')
atomic_json(launch / 'push-attempt-r02.json', {'time': now().isoformat(),
    'notebook_sha256': review['notebook_sha256'],
    'checker_sha256': sha(review_path),
    'prior_attempt_sha256': sha(launch / 'push-attempt.json'),
    'reconciliation_sha256': sha(launch / 'push-reconciliation.json'),
    'inventory_sha256': sha(launch / 'inventory-r02.json'),
    'mutation_retry_limit': 1})
result = api.kernels_push(str(launch / 'kernel'), timeout='3600', acc='NvidiaTeslaT4').to_dict()
atomic_json(launch / 'push-result-r02.json', result)
assert result.get('versionNumber') == 1
assert not any(result.get(k) for k in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
actual = result['ref'].removeprefix('/code/')
assert actual == meta['id']
with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30,
                 handoff=str(root / 'outputs/handoff/v22/V27-NOW.md')) as document:
    claim = next(c for c in document['claims'] if c['job'] == job)
    claim.update(status='running', notebook_version=1, submitted_at=now().isoformat())
status = str(api.kernels_status(actual).status).split('.')[-1]
with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30,
                 handoff=str(root / 'outputs/handoff/v22/V27-NOW.md')) as document:
    observe_remote_status(next(c for c in document['claims'] if c['job'] == job), status, at=now())
helper = root / '.worktrees/ship/work/v24b/kaggle_common.py'
node = next(n for n in ast.parse(helper.read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'share')
exec(compile(ast.Module(body=[node], type_ignores=[]), str(helper), 'exec'))
share(api, identity.username, 'kernels', actual, launch / 'privacy.json')
atomic_json(work / 'launch.json', {'time': now().isoformat(), 'job': job, 'account': account,
    'submitted': True, 'status': status, 'cap_hours': 1, 'new_data_upload': False,
    'push_result': str((launch / 'push-result-r02.json').relative_to(root)),
    'original_failure_preserved': True})
print(json.dumps({'job': job, 'submitted': True, 'status': status, 'private_group_shared': True}))
