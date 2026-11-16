import copy
import datetime
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path[:0] = ['scripts', 'outputs/kaggle/group-sharing-20261105-01']
from kaggle_claims import edit_claims
from share_records import metadata, principals
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest

account = 'acc16'
jobid = 'v20-i13-lr-b-01'
job = Path('kaggle/jobs') / jobid
root = Path('outputs/kaggle') / jobid / 'launch'
root.mkdir(parents=True, exist_ok=True)
root.chmod(0o700)
load = lambda p: json.loads(Path(p).read_text())
now = lambda: datetime.datetime.now().astimezone()
def save(name, data):
    p = root / name
    p.write_text(json.dumps(data, indent=2, default=str) + '\n')
    p.chmod(0o600)

pre = load(job / 'preflight.json')
assert pre['authorization'] == 'USER PRE-APPROVED v20.6'
assert pre['estimate_hours'] == 4
assert hashlib.sha256((job / 'kernel/notebook.ipynb').read_bytes()).hexdigest() == pre['notebook_sha256']
assert load(job / 'cpu-preflight.json')['passed']
assert not (root / 'push-attempt.json').exists(), 'Reconcile existing push without repeating it'
assert not any(c['job'] == jobid for c in load('outputs/handoff/kaggle-claims.json')['claims'])
mapping = load('kaggle/accounts.local.json')
folder = Path(mapping[account]).expanduser()
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api = KaggleApi()
api.authenticate()
with api.build_kaggle_client() as client:
    req = IntrospectTokenRequest()
    req.token = client.api_token
    identity = client.security.oauth_client.introspect_token(req)
    assert identity.active
    owner = identity.username
helper = Path('work/v208-i08/launch.py').read_text()
start = helper.index('def share(kind,ref):')
end = helper.index("\nwith KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:", start)
exec(helper[start:end], globals())
dataset = owner + '/' + jobid + '-input'
(job / 'input/dataset-metadata.json').write_text(json.dumps({
    'id': dataset, 'title': 'ZAIC ' + jobid + ' private train inputs',
    'licenses': [{'name': 'other'}]}) + '\n')
if (root / 'dataset-attempt.json').exists():
    result = load(root / 'dataset-create.json')
    assert result['status'] == 'Ok'
    assert result['ref'].removeprefix('/datasets/') == dataset
else:
    save('dataset-attempt.json', {'time': now().isoformat()})
    result = api.dataset_create_new(str(job / 'input'), public=False, quiet=True, convert_to_csv=False).to_dict()
    save('dataset-create.json', result)
    assert not result.get('error')
for _ in range(36):
    if json.loads(api.dataset_status(dataset, format='json'))['status'] == 'ready':
        break
    time.sleep(5)
else:
    raise RuntimeError('Dataset pending; reconcile without duplicate creation')
share('datasets', dataset)
listing = api.dataset_list_files(dataset, page_size=100).to_dict()
save('input-files.private.json', listing)
assert not listing.get('nextPageToken')
assert {r['name'] for r in listing['datasetFiles']} == {'fit-plan.zlib', 'fit-worker.py'}
source_read = root / 'source-read'
source_read.mkdir(exist_ok=True)
api.dataset_download_file(dataset, 'fit-worker.py', path=source_read, quiet=True, unzip=True)
assert hashlib.sha256((source_read / 'fit-worker.py').read_bytes()).hexdigest() == pre['worker_sha256']
save('source-access.json', {'private': True, 'actual_worker_read': True,
    'worker_hash_matches': True, 'input_file_count': 2, 'model_source': 'public-pinned-HF'})
q = api.quota_view().gpu_quota
remaining = (q.total_time_allowed - q.time_used - q.time_reserved).total_seconds() / 3600
assert remaining >= pre['estimate_hours'] + 3 and q.time_reserved.total_seconds() == 0
inventory = []
for kernel in api.kernels_list(mine=True, page_size=100, sort_by='dateRun'):
    if not kernel.ref:
        info = json.loads(kernel.to_json())
        assert set(info) <= {'title', 'lastRunTime'} and info.get('lastRunTime', '').startswith('2010-04-01')
        inventory.append({'status': 'ANCIENT_NO_REF_PLACEHOLDER'})
        continue
    try:
        status = str(api.kernels_status(kernel.ref).status).split('.')[-1]
    except Exception as error:
        if getattr(getattr(error, 'response', None), 'status_code', None) != 404:
            raise
        status = 'NO_SAVED_SESSION_404'
    row = {'ref': kernel.ref, 'status': status}
    if status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}:
        with api.build_kaggle_client() as client:
            assert metadata(client, {'kind': 'kernels', 'ref': kernel.ref})['enableGpu'] is False
        row['preserved_cpu_only'] = True
    inventory.append(row)
save('inventory.json', {'time': now().isoformat(), 'remaining_hours': remaining,
                        'quota': q.to_dict(), 'kernels': inventory})
meta = {'id': owner + '/notebook-zaic26-' + jobid, 'title': 'ZAIC26 ' + jobid,
        'code_file': 'notebook.ipynb', 'language': 'python', 'kernel_type': 'notebook',
        'is_private': True, 'enable_gpu': True, 'enable_internet': True,
        'dataset_sources': [dataset], 'competition_sources': [], 'kernel_sources': []}
(job / 'kernel/kernel-metadata.json').write_text(json.dumps(meta, indent=2) + '\n')
claim = {'account': account, 'session': 'V20', 'job': jobid, 'kernel_slug': meta['id'],
    'status': 'claimed', 'claimed_at': now().isoformat(),
    'expected_end': (now() + datetime.timedelta(hours=4)).isoformat(),
    'gpu_hours_estimate': 4, 'quota_at_claim': remaining,
    'authorization': 'USER PRE-APPROVED v20.6', 'attempt': 1,
    'note': 'I13 lowerLR5e-5 matched1600source prefix;single GPU/process;4h includes H50/I10;no evaluation labels/final states;full G1/public gates unchanged.'}
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
    assert not any(c['account'] == account and c['status'] in {'running', 'claimed', 'unavailable'} for c in doc['claims'])
    assert not any(c['job'] == jobid for c in doc['claims'])
    doc['claims'].append(claim)
save('claim.json', claim)
save('push-attempt.json', {'time': now().isoformat()})
result = api.kernels_push(str(job / 'kernel'), timeout='14400', acc='NvidiaTeslaT4').to_dict()
save('push-result.json', result)
assert result['versionNumber'] == 1
assert not result.get('invalidDatasetSources') and not result.get('invalidKernelSources') and not result.get('error')
actual = result['ref'].removeprefix('/code/')
assert actual.split('/')[0] == owner
meta['id'] = actual
(job / 'kernel/kernel-metadata.json').write_text(json.dumps(meta, indent=2) + '\n')
with edit_claims(handoff='research/lifemate/V20-NOW.md') as doc:
    c = next(c for c in doc['claims'] if c['job'] == jobid)
    c.update(status='running', kernel_slug=actual, submitted_at=now().isoformat(),
             notebook_version=1, next_status_after=(now() + datetime.timedelta(minutes=15)).isoformat())
share('kernels', actual)
with api.build_kaggle_client() as client:
    m = metadata(client, {'kind': 'kernels', 'ref': actual})
    save('attachment.private.json', m)
    assert m['isPrivate'] and m['enableGpu'] and len(m.get('datasetDataSources', [])) == 1
    assert not m.get('kernelDataSources')
save('privacy.json', {'verified_private': True, 'group_editor_verified': True,
    'actual_input_read_verified': True, 'single_dataset_attached': True})
print(json.dumps({'job': jobid, 'account': account, 'submitted': True,
    'private_shared': True, 'cap_hours': 4, 'quota_before': remaining}), flush=True)
