"""Launch one preregistered v24 synthetic-only inference shard privately."""
import base64
import copy
import datetime
import hashlib
import json
import os
import runpy
import sys
import time
from pathlib import Path

sys.path[:0] = ['.worktrees/train/scripts', '.worktrees/train/src', 'work/v23a', 'outputs/kaggle/group-sharing-20261105-01']
from kaggle_claims import edit_claims
from checkpoint_source import transfer_for, verify_dataset
from share_records import metadata, principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest

os.umask(0o077)
index = int(sys.argv[1])
assert index == 0
account = 'acc6'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = lambda: datetime.datetime.now().astimezone()
bus = Path('outputs/handoff/v22')
manifest = load('work/v24a/mining-tail/manifest.json')
record = manifest['shards'][index]
jobid = record['job']
job = Path('kaggle/jobs') / jobid
plan = load(job / 'plan.local.json')
pre = load(job / 'preflight.json')
assert plan['training'] is False and plan['authorization'] == 'USER-APPROVED v24-A V7'
assert plan['hard_wall_seconds'] == 3600 and not plan.get('external_assets')
assert pre['plan_sha256'] == record['plan_sha256'] == sha(job / 'plan.local.json')
assert pre['notebook_sha256'] == sha(job / 'kernel/notebook.ipynb')
assert pre['worker_sha256'] == sha(job / 'input/v22-worker.py')
assert load(job / 'cpu-preflight.json')['passed']
assert all('scoring' not in n and not n.startswith('pools/') for n in plan['files'])
spec = json.loads(base64.b64decode(plan['files']['spec.json']))
best = load(bus / 'A2B.json')['solution1_llm']
assert spec['alpha'] == 1 and spec['adapter_sha256'] == best['adapter_sha256']
assert spec['job'] == best['source_job']
assert now() + datetime.timedelta(seconds=3600, minutes=20) < now().replace(hour=18, minute=0, second=0), 'Finish acc6 before the next final-public wave; acc3 stays reserved for F4syn'
root = Path('outputs/kaggle') / jobid / 'launch'
root.mkdir(parents=True, exist_ok=True)
def save(name, value):
    (root / name).write_text(json.dumps(value, indent=2, default=str) + '\n')
mapping = load('kaggle/accounts.local.json')
def token(acc):
    return (Path(mapping[acc]).expanduser() / 'access_token').read_text().strip()
folder = Path(mapping[account]).expanduser()
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
os.environ['KAGGLE_API_TOKEN'] = token(account)
from kaggle.api.kaggle_api_extended import KaggleApi
api = KaggleApi()
api.authenticate()
api.upload_complete = runpy.run_path('work/v23a/chunked-upload.py')['upload_complete']
api.MAX_UPLOAD_RESUME_ATTEMPTS = 3
with api.build_kaggle_client() as client:
    req = IntrospectTokenRequest(); req.token = client.api_token
    identity = client.security.oauth_client.introspect_token(req)
    assert identity.active
owner = identity.username

def share(kind, ref, owner_account, target=None):
    with KaggleClient(api_token=token(owner_account)) as client:
        m = metadata(client, {'kind': kind, 'ref': ref})
        assert m['isPrivate']
        request = GetIamPolicyRequest.from_dict({'resourceId': {'type': 'KAGGLE_RESOURCE_TYPE_' + kind.upper(), 'id': m['id']}})
        before = client.security.iam_client.get_iam_policy(request).to_dict()
        assert before['owner']['user']['avatar']['userName'] == ref.split('/')[0]
        bindings = copy.deepcopy(before.get('bindings', []))
        editor = next((b for b in bindings if b['role'] == 'CANONICAL_ROLE_EDITOR'), None)
        if editor is None:
            editor = {'role': 'CANONICAL_ROLE_EDITOR', 'members': []}; bindings.append(editor)
        if not any(p.get('group', {}).get('id') == 5572999 for p in editor.get('members', [])):
            editor.setdefault('members', []).append({'group': {'id': 5572999}})
        if target is not None and not any(p.get('user', {}).get('id') == target for b in bindings for p in b.get('members', [])):
            viewer = next((b for b in bindings if b['role'] == 'CANONICAL_ROLE_VIEWER'), None)
            if viewer is None:
                viewer = {'role': 'CANONICAL_ROLE_VIEWER', 'members': []}; bindings.append(viewer)
            viewer.setdefault('members', []).append({'user': {'id': target}})
        if bindings != before.get('bindings', []):
            client.security.iam_client.set_iam_policy(SetIamPolicyRequest.from_dict({'resourceId': request.to_dict()['resourceId'], 'policy': {'bindings': bindings}}))
        after = client.security.iam_client.get_iam_policy(request).to_dict()
        assert before['owner'] == after['owner'] and principals(before) <= principals(after)
        assert metadata(client, {'kind': kind, 'ref': ref})['isPrivate']
        assert any(p.get('group', {}).get('id') == 5572999 for b in after['bindings'] for p in b.get('members', []))
        save('sharing-' + kind + '-' + str(m['id']) + '.json', {'ref': ref, 'before': before, 'after': after})

transport = transfer_for(best['source_job'], 'c00001646', inference=True)
assert transport['dataset_ref'] == best['dataset_slug'] and transport['private']
share('datasets', transport['dataset_ref'], 'acc11', identity.user_id)
verify_dataset(api, transport, root / 'source-read', 'fit/checkpoints/c00001646/training.json', spec['checkpoint_record_sha256'], metadata)
dataset = owner + '/zaic26-' + jobid + '-input'
stage = job / 'input'
(stage / 'dataset-metadata.json').write_text(json.dumps({'id': dataset, 'title': 'ZAIC26 ' + jobid + ' synthetic-only inference', 'licenses': [{'name': 'other'}]}) + '\n')
if not (root / 'dataset-create.json').exists():
    assert not (root / 'dataset-attempt.json').exists(), 'Reconcile an existing upload attempt'
    save('dataset-attempt.json', {'time': now().isoformat(), 'ref': dataset})
    result = api.dataset_create_new(str(stage), public=False, quiet=True, convert_to_csv=False).to_dict()
    save('dataset-create.json', result)
    assert not result.get('error')
for _ in range(25):
    try:
        ready = json.loads(api.dataset_status(dataset, format='json'))['status'] == 'ready'
    except Exception as error:
        if getattr(getattr(error, 'response', None), 'status_code', None) != 403:
            raise
        ready = False
    if ready:
        break
    time.sleep(2)
else:
    raise RuntimeError('Private input is not ready; preserve the recorded upload')
share('datasets', dataset, account)
readback = root / 'input-read'; readback.mkdir(exist_ok=True)
for name in ['v22-plan.zlib', 'v22-worker.py']:
    api.dataset_download_file(dataset, name, path=readback, quiet=True, unzip=True)
    assert sha(readback / name) == sha(stage / name)
sources = [dataset, transport['dataset_ref']]
meta = {'id': owner + '/zaic26-' + jobid, 'title': 'ZAIC26 ' + jobid, 'code_file': 'notebook.ipynb', 'language': 'python', 'kernel_type': 'notebook', 'is_private': True, 'enable_gpu': True, 'enable_internet': True, 'dataset_sources': sources, 'competition_sources': [], 'kernel_sources': []}
(job / 'kernel/kernel-metadata.json').write_text(json.dumps(meta, indent=2) + '\n')
assert not (root / 'push-attempt.json').exists(), 'Reconcile the existing push; never duplicate it'
with edit_claims(handoff=str(bus / 'A-NOW.md')) as doc:
    assert not any(c['job'] == jobid for c in doc['claims'])
    assert not any(c['account'] == account and c.get('status') in {'running', 'claimed', 'reserved', 'unavailable'} for c in doc['claims'])
    quota = api.quota_view().gpu_quota
    remaining = (quota.total_time_allowed - quota.time_used - quota.time_reserved).total_seconds() / 3600
    assert remaining >= 1.7 and quota.time_reserved.total_seconds() == 0
    inventory, page = [], 1
    while True:
        kernels = api.kernels_list(mine=True, page=page, page_size=100, sort_by='dateRun')
        for kernel in kernels:
            if not kernel.ref:
                assert json.loads(kernel.to_json()).get('lastRunTime', '').startswith('2010-04-01')
                continue
            assert kernel.ref != meta['id'], 'Never overwrite an existing kernel'
            try:
                status = str(api.kernels_status(kernel.ref).status).split('.')[-1]
            except Exception as error:
                if getattr(getattr(error, 'response', None), 'status_code', None) != 404: raise
                status = 'NO_SAVED_SESSION_404'
            if status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}:
                with api.build_kaggle_client() as client:
                    existing = metadata(client, {'kind': 'kernels', 'ref': kernel.ref})
                if status == 'NO_SAVED_SESSION_404' and existing.get('currentVersionNumber') is None:
                    assert datetime.datetime.fromisoformat(existing['lastRunTime'].replace('Z', '+00:00')) < now() - datetime.timedelta(days=1)
                else:
                    assert existing['enableGpu'] is False, 'An existing GPU notebook must remain untouched'
            inventory.append({'ref': kernel.ref, 'status': status})
        if len(kernels) < 100: break
        page += 1
    save('inventory.json', {'time': now().isoformat(), 'quota': quota.to_dict(), 'remaining_hours': remaining, 'kernels': inventory})
    claim = {'account': account, 'session': 'V24A', 'job': jobid, 'kernel_slug': meta['id'], 'status': 'claimed', 'claimed_at': now().isoformat(), 'expected_end': (now() + datetime.timedelta(seconds=3600)).isoformat(), 'gpu_hours_estimate': 1.0, 'quota_at_claim': remaining, 'authorization': plan['authorization'], 'attempt': 1, 'note': 'V7 gold-text inference on 133 unobserved original V7 synthetic sources; no labels or final states uploaded; no training.'}
    doc['claims'].append(claim)
    save('claim.json', claim)
save('push-attempt.json', {'time': now().isoformat()})
result = api.kernels_push(str(job / 'kernel'), timeout='3600', acc='NvidiaTeslaT4').to_dict()
save('push-result.json', result)
assert result['versionNumber'] == 1 and not any(result.get(k) for k in ['invalidDatasetSources', 'invalidKernelSources', 'error'])
actual = result['ref'].removeprefix('/code/')
assert actual.split('/')[0] == owner
with edit_claims(handoff=str(bus / 'A-NOW.md')) as doc:
    entry = next(c for c in doc['claims'] if c['job'] == jobid)
    entry.update(status='running', kernel_slug=actual, submitted_at=now().isoformat(), notebook_version=1, next_status_after=(now() + datetime.timedelta(minutes=15)).isoformat())
share('kernels', actual, account)
with api.build_kaggle_client() as client:
    attached = metadata(client, {'kind': 'kernels', 'ref': actual})
    assert attached['isPrivate'] and attached['enableGpu'] and set(attached['datasetDataSources']) == set(sources)
save('privacy.json', {'verified_private': True, 'group_editor_verified': True, 'actual_input_read_verified': True})
for name in ['plan.local.json', 'preflight.json', 'cpu-preflight.json']:
    (root / name).write_bytes((job / name).read_bytes())
save('ready.json', {'job': jobid, 'account': account, 'status': 'RUNNING', 'expected_end': claim['expected_end'], 'rows': record['rows']})
print(json.dumps({'job': jobid, 'account': account, 'status': 'RUNNING', 'rows': record['rows'], 'expected_end': claim['expected_end']}), flush=True)
