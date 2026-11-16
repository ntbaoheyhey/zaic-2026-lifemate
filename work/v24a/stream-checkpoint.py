"""Transport a collected lane A final checkpoint without local tensors."""
import argparse
import copy
import datetime
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import requests
from kagglesdk import KaggleClient
from kagglesdk.blobs.types.blob_api_service import ApiBlobType, ApiStartBlobUploadRequest
from kagglesdk.datasets.types.dataset_api_service import ApiCreateDatasetRequest, ApiDatasetNewFile
from kagglesdk.kernels.types.kernels_api_service import ApiListKernelSessionOutputRequest
from kagglesdk.security.types.iam_service import GetIamPolicyRequest, SetIamPolicyRequest
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest

sys.path.insert(0, 'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata, principals

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('job', help='Registered lane A parent job with an exact collected final checkpoint')
parser.add_argument('--inventory-only',action='store_true')
parser.add_argument('--public-only', action='store_true', help='Publish verified inference files as soon as adapter upload completes')
args=parser.parse_args()
parent_job=args.job
assert Path(parent_job).name == parent_job
registered=json.loads(Path('outputs/handoff/v22/v24A-public-plan.json').read_text())
allowed={r['job'] for r in registered['jobs']} | {r['job'] for r in registered['soup']['parent_jobs']}
waves=json.loads(Path('outputs/handoff/v22/v24A-W2a-plan.json').read_text())
allowed |= {r['job'] for r in waves['arms'].values()}
assert parent_job in allowed, 'Require a preregistered lane A public or continuation parent'
parent_plan=json.loads((Path('outputs/kaggle')/parent_job/'launch/plan.local.json').read_text())
args.arm=parent_plan['config']['arm_name']
claims=json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
claim=next(c for c in claims if c['job']==parent_job)
assert claim['session'] in {'V22A','V23A','V24A'} and claim['status'] in {'done','failed'}
account=claim['account'];assert account!='acc13'
collected=Path('outputs/kaggle')/parent_job/'collected'
collection=json.loads((collected/'collection.json').read_text())
assert collection['job']==parent_job and collection['weights_downloaded'] is False
full_root=Path('work/v23a')/(parent_job+'-checkpoint-transfer')
root=Path('work/v23a')/(parent_job+('-checkpoint-public' if args.public_only else '-checkpoint-transfer'))
root.parent.mkdir(exist_ok=True)
root.mkdir(mode=0o700, exist_ok=True)
root.chmod(0o700)
load = lambda p: json.loads(Path(p).read_text())
now = lambda: datetime.datetime.now().astimezone()
def save(name, data):
    p = root / name
    p.write_text(json.dumps(data, indent=2, default=str) + '\n')
    p.chmod(0o600)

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
source=claim['kernel_slug']
latest=load(collected/'fit/latest.json')
checkpoint=latest['checkpoint']
prefix='fit/checkpoints/'+checkpoint+'/'
record=load(collected/(prefix+'resume-receipt.json'))
training=load(collected/(prefix+'training.json'))
assert record['next_position']=={k:latest[k] for k in ('epoch','cursor','sources_seen')}
assert record['fingerprint']==training['state']['fingerprint']
assert not training['state']['nonfinite_loss']
pins={prefix+k:v for k,v in record['files_sha256'].items()}
for name in ['fit/latest.json','fit/input-provenance.json',prefix+'resume-receipt.json']:
    pin=hashlib.sha256((collected/name).read_bytes()).hexdigest()
    assert pin==collection['files_sha256'][name]
    pins[name]=pin
for name,pin in pins.items():
    if (collected/name).exists():
        assert hashlib.sha256((collected/name).read_bytes()).hexdigest()==pin==collection['files_sha256'][name]
assert prefix+'optimizer.pt' in pins
assert prefix+'adapter/adapter_model.safetensors' in pins
if args.public_only:
    del pins[prefix+'optimizer.pt']
assert all(name.startswith(prefix) or name in {'fit/latest.json','fit/input-provenance.json'} for name in pins)
tag=hashlib.sha256((parent_job+':'+checkpoint).encode()).hexdigest()[:10]
dataset_slug='zaic26-v24a-'+args.arm.lower()+'-'+tag+('-inference' if args.public_only else '-resume')
assert 6 <= len(dataset_slug) <= 50
dataset = owner + '/' + dataset_slug
previous_attempt = root / 'dataset-attempt.private.json'
if previous_attempt.exists():
    previous_result = load(root / 'dataset-create.private.json')
    assert previous_result.get('error') == 'Path must be unique', 'Reconcile the existing attempt; do not create again'
    assert not (root / 'transfer.json').exists()
    # The API strips directory components from blob names. Identical provenance
    # copies collide, so retry only after proving the failed dataset is absent.
    try:
        api.dataset_status(dataset, format='json')
    except Exception as error:
        assert getattr(getattr(error, 'response', None), 'status_code', None) in (403, 404)
    else:
        raise RuntimeError('Dataset already exists; reconcile it without creating')
    assert not any(item.ref == dataset for item in api.dataset_list(mine=True, search=dataset_slug))
    previous_attempt.rename(root / 'dataset-attempt-r01.private.json')
    (root / 'dataset-create.private.json').rename(root / 'dataset-create-r01.private.json')
urls = {}
with api.build_kaggle_client() as client:
    assert metadata(client, {'kind': 'kernels', 'ref': source})['isPrivate']
    source_owner, source_slug = source.split('/')
    cursor = None
    for _ in range(50):
        req = ApiListKernelSessionOutputRequest()
        req.user_name = source_owner
        req.kernel_slug = source_slug
        req.version_label = api._kernel_version_label(str(claim['notebook_version']))
        api._set_paging(req, 100, cursor)
        reply = client.kernels.kernels_api_client.list_kernel_session_output(req)
        for item in reply.files or []:
            if item.file_name in pins:
                name = item.file_name
                assert name not in urls
                urls[name] = item.url
        cursor = reply.next_page_token
        if not cursor:
            break
    else:
        raise RuntimeError('Incomplete source inventory')
assert set(urls) == set(pins)
save('inventory.json',{'parent_job':parent_job,'source_version':claim['notebook_version'],'checkpoint':checkpoint,'files_sha256':pins,'weights_written_locally':False})
if args.inventory_only:
    print(json.dumps({'arm':args.arm,'checkpoint':checkpoint,'files':len(pins),'complete_remote_inventory':True,'gpu_jobs_launched':0}))
    raise SystemExit(0)

class HashReader:
    """Bound memory and recover interrupted source reads with verified byte ranges."""
    def __init__(self, response, length):
        self.url = response.url
        self.length = length
        self.bytes_read = 0
        self.digest = hashlib.sha256()
        self.buffer = b""
        self.etag = response.headers.get("ETag")
        self.next_progress = 64 * 1024 * 1024

    def __len__(self):
        return self.length

    def read(self, amount=-1):
        if self.bytes_read == self.length:
            return b""
        amount = 1024 * 1024 if amount is None or amount < 0 else min(amount, 1024 * 1024)
        if not self.buffer:
            start = self.bytes_read
            end = min(start + 4 * 1024 * 1024, self.length) - 1
            headers = {"Range": f"bytes={start}-{end}", "Accept-Encoding": "identity"}
            if self.etag:
                headers["If-Match"] = self.etag
            for attempt in range(3):
                try:
                    with requests.get(self.url, headers=headers, stream=True, timeout=(30, 60)) as part:
                        expected = f"bytes {start}-{end}/{self.length}"
                        if part.status_code != 206 or part.headers.get("Content-Range") != expected:
                            raise ValueError("Source did not honor exact byte range")
                        if self.etag and part.headers.get("ETag") != self.etag:
                            raise ValueError("Source ETag changed during transfer")
                        payload = part.content
                        if len(payload) != end - start + 1:
                            raise ValueError("Incomplete byte-range payload")
                    self.buffer = payload
                    break
                except requests.RequestException:
                    print(json.dumps({"range_start": start, "retry": attempt + 1, "state": "source_read_interrupted"}), flush=True)
                    if attempt == 2:
                        raise RuntimeError("Source byte-range retries exhausted") from None
                    time.sleep(attempt + 1)
        chunk, self.buffer = self.buffer[:amount], self.buffer[amount:]
        self.bytes_read += len(chunk)
        self.digest.update(chunk)
        if self.bytes_read >= self.next_progress:
            print(json.dumps({'state': 'progress', 'bytes': self.bytes_read, 'total': self.length}), flush=True)
            self.next_progress += 64 * 1024 * 1024
        return chunk

receipts = []
tokens = load(root / 'upload-tokens.private.json') if (root / 'upload-tokens.private.json').exists() else {}
for name in sorted(pins):
    if args.public_only and name not in tokens:
        for waiting in range(360):
            previous={}
            previous_path=full_root/'upload-tokens.private.json'
            if previous_path.exists():
                try: previous=load(previous_path)
                except json.JSONDecodeError: pass
            if name in previous:
                entry=previous[name]
                assert entry['receipt']['sha256']==pins[name]
                assert entry['receipt']['upload_status'] in (200,201)
                tokens[name]=entry
                save('upload-tokens.private.json',tokens)
                break
            if not name.endswith('adapter_model.safetensors'):
                break
            if waiting % 12 == 0:
                print(json.dumps({'state':'waiting_for_verified_adapter_blob','parent_job':parent_job}),flush=True)
            time.sleep(10)
        else:
            raise RuntimeError('Adapter transfer needs reconciliation before public publication')
    if name in tokens:
        receipt = tokens[name]['receipt']
        assert receipt['sha256'] == pins[name] and receipt['upload_status'] in (200, 201)
        receipts.append(receipt)
        continue
    with requests.get(urls[name], stream=True, timeout=(30, 120)) as response:
        if response.status_code != 200:
            raise RuntimeError('Source read HTTP ' + str(response.status_code))
        length = int(response.headers['Content-Length'])
        assert 0 < length < 12 * 1024**3 and response.headers.get('Content-Encoding', 'identity') == 'identity'
        req = ApiStartBlobUploadRequest()
        req.type = ApiBlobType.DATASET
        req.name = name
        req.content_length = length
        req.last_modified_epoch_seconds = int(time.time())
        with api.build_kaggle_client() as client:
            upload = client.blobs.blob_api_client.start_blob_upload(req)
        reader = HashReader(response, length)
        print(json.dumps({'file': name, 'bytes': length, 'state': 'streaming'}), flush=True)
        result = requests.put(upload.create_url, data=reader, headers={'Content-Length': str(length)}, timeout=(30, 300))
        if result.status_code not in (200, 201):
            raise RuntimeError('Blob upload HTTP ' + str(result.status_code))
        assert reader.bytes_read == length and reader.digest.hexdigest() == pins[name]
        receipt = {'file': name, 'bytes': length, 'sha256': reader.digest.hexdigest(), 'matches_parent_checkpoint': True,
                   'upload_status': result.status_code, 'local_weight_file_written': False}
        tokens[name] = {'token': upload.token, 'receipt': receipt}
        save('upload-tokens.private.json', tokens)
        receipts.append(receipt)
        print(json.dumps(receipt), flush=True)
assert len(receipts) == len(pins)
req = ApiCreateDatasetRequest()
req.title=('ZAIC26 private '+args.arm+' '+checkpoint+' checkpoint')[:50]
req.slug = dataset_slug
req.owner_slug = owner
req.license_name = 'other'
req.description = 'Private exact final checkpoint, optimizer and provenance for v24 public measurement and continuation. Original SHA256 pins; no public inputs, evaluation labels or final states.'
req.is_private = True
req.files = []
unique_names = {}
for name in sorted(tokens):
    basename = Path(name).name
    pin = tokens[name]['receipt']['sha256']
    if basename in unique_names:
        assert unique_names[basename] == pin, 'Distinct files cannot share a flat dataset path'
        continue
    unique_names[basename] = pin
    item = ApiDatasetNewFile()
    item.token = tokens[name]['token']
    req.files.append(item)
save('dataset-attempt.private.json', {'time': now().isoformat(), 'ref': dataset, 'file_names': sorted(pins)})
with api.build_kaggle_client() as client:
    created = client.datasets.dataset_api_client.create_dataset(req).to_dict()
save('dataset-create.private.json', created)
assert not created.get('error'), 'Reconcile recorded creation error'
for _ in range(36):
    try:
        status = json.loads(api.dataset_status(dataset, format='json'))['status']
    except Exception:
        status = 'not_ready'
    if status == 'ready':
        break
    time.sleep(5)
else:
    raise RuntimeError('Reconcile existing dataset readiness before any further action')
# Reuse the already verified scoped group-sharing helper without duplicating a resource.
helper = Path('work/v208-i08/launch.py').read_text()
start = helper.index('def share(kind,ref):')
end = helper.index("\nwith KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as c:", start)
exec(helper[start:end], globals())
share('datasets', dataset)
with api.build_kaggle_client() as client:
    meta = metadata(client, {'kind': 'datasets', 'ref': dataset})
    assert meta['isPrivate']
listing = api.dataset_list_files(dataset, page_size=100).to_dict()
save('dataset-files.private.json', listing)
assert not listing.get('nextPageToken')
remote_names = {item['name'] for item in listing.get('datasetFiles', [])}
assert remote_names == set(unique_names), 'Reconcile unexpected dataset path layout'
save('transfer.json', {'time': now().isoformat(), 'account': account, 'parent_job':parent_job, 'next_position':record['next_position'], 'files': receipts,
    'purpose': 'inference' if args.public_only else 'exact_resume', 'optimizer_included': not args.public_only,
    'private': True, 'group_editor_verified': True, 'gpu_hours': 0, 'local_weight_file_written': False,
    'dataset_id': meta['id'], 'dataset_ref':dataset,'checkpoint':checkpoint,'attachment_verified': False,
    'storage_layout': 'flat_basename', 'storage_paths': {name: Path(name).name for name in pins}})
print(json.dumps({'files':len(pins),'checkpoint':checkpoint, 'private': True, 'group_editor_verified': True, 'gpu_hours': 0,
    'local_weight_file_written': False, 'attachment_verified': False}), flush=True)
