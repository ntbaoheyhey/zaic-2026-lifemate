"""Preserve a diagnosed v21 probe-failure checkpoint without local tensors."""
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

parent_job=sys.argv[1]
allowed={'v21-c2-seg02-r02':'acc9','v21-r1-seg02':'acc14','v21-c3-seg03':'acc10'}
assert parent_job in allowed
account=allowed[parent_job]
collected=Path('outputs/kaggle')/parent_job/'collected'
collection=json.loads((collected/'collection.json').read_text())
assert collection['remote_status']=='ERROR'
assert not any(p.stat().st_size for p in collected.glob('probe/*.jsonl'))
assert 'ModuleNotFoundError' in (collected/'probe.log').read_text() and 'v20_score_g0' in (collected/'probe.log').read_text()
root=Path('work/v21')/(parent_job+'-probe-transfer')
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
source = load(Path('kaggle/jobs')/parent_job/'kernel/kernel-metadata.json')['id']
record = load(collected/'fit/resume-receipt.json')
training=load(collected/'fit/training.json')
assert record['next_position']==training['next_position']
assert record['fingerprint']==training['guard']['fingerprint']
pins = {'fit/'+k:v for k,v in record['files_sha256'].items()}
for name in ['input-provenance.json','fit/resume-receipt.json']:
    pins[name]=hashlib.sha256((collected/name).read_bytes()).hexdigest()
pins.pop('fit/optimizer.pt')
assert len(pins)==8
dataset_slug='zaic26-'+parent_job+'-probe'
dataset = owner + '/' + dataset_slug
assert not (root / 'dataset-attempt.private.json').exists(), 'Reconcile the existing attempt; do not create again'
urls = {}
with api.build_kaggle_client() as client:
    assert metadata(client, {'kind': 'kernels', 'ref': source})['isPrivate']
    source_owner, source_slug = source.split('/')
    cursor = None
    for _ in range(50):
        req = ApiListKernelSessionOutputRequest()
        req.user_name = source_owner
        req.kernel_slug = source_slug
        req.version_label = api._kernel_version_label('1')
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

class HashReader:
    """Bound memory and recover interrupted source reads with verified byte ranges."""
    def __init__(self, response, length):
        self.url = response.url
        self.length = length
        self.bytes_read = 0
        self.digest = hashlib.sha256()
        self.buffer = b""
        self.etag = response.headers.get("ETag")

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
        return chunk

receipts = []
tokens = load(root / 'upload-tokens.private.json') if (root / 'upload-tokens.private.json').exists() else {}
for name in sorted(pins):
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
assert len(receipts) == 8
req = ApiCreateDatasetRequest()
req.title='ZAIC26 private '+parent_job+' checkpoint'
req.slug = dataset_slug
req.owner_slug = owner
req.license_name = 'other'
req.description = 'Private retained v21 adapter and provenance for inference-only probes with exact SHA256 pins for authorized probe recovery and continuation. No evaluation labels or final states.'
req.is_private = True
req.files = []
for name in sorted(tokens):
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
save('transfer.json', {'time': now().isoformat(), 'account': account, 'parent_job':parent_job, 'next_position':record['next_position'], 'files': receipts,
    'private': True, 'group_editor_verified': True, 'gpu_hours': 0, 'local_weight_file_written': False,
    'dataset_id': meta['id'], 'attachment_verified': False})
print(json.dumps({'files': 8, 'private': True, 'group_editor_verified': True, 'gpu_hours': 0,
    'local_weight_file_written': False, 'attachment_verified': False}), flush=True)
