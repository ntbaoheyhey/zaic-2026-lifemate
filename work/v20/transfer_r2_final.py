import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

root = Path('work/v20/r2-input-transfer')
root.mkdir(exist_ok=False)
assert shutil.disk_usage('.').free / 2**30 >= 120
mapping = json.loads(Path('kaggle/accounts.local.json').read_text())
folder = Path(mapping['acc4']).expanduser()
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
from kagglesdk import KaggleClient
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest

sys.path.insert(0, 'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata

api = KaggleApi()
api.authenticate()
claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
claim = next(c for c in claims if c['job'] == 'v193-r2-original-pilot-01')
spec = json.loads(Path('kaggle/jobs/v20-g0-r-01/plan.local.json').read_text())['r2_spec']
target = root / 'download'
target.mkdir()
api.kernels_output(claim['kernel_slug'] + '/1', path=str(target), file_pattern=r'^training/checkpoint-000060-000064/adapter_model\.safetensors$', quiet=True, page_size=100)
adapter = target / 'training' / spec['checkpoint'] / 'adapter_model.safetensors'
def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()
assert digest(adapter) == spec['adapter_sha256']['adapter_model.safetensors']
upload = root / 'upload'
upload.mkdir()
source = Path('outputs/kaggle/v193-r2-original-pilot-01/results-core/training')
files = {
    'r2-run.json': source / 'run.json',
    'r2-progress.json': source / spec['checkpoint'] / 'progress.json',
    'adapter_config.json': source / spec['checkpoint'] / 'adapter_config.json',
    'adapter_model.safetensors': adapter,
}
pins = {
    'r2-run.json': spec['training_run_sha256'],
    'r2-progress.json': spec['progress_sha256'],
    **spec['adapter_sha256'],
}
for name, path in files.items():
    assert digest(path) == pins[name]
    os.link(path, upload / name)
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as client:
    request = IntrospectTokenRequest()
    request.token = client.api_token
    identity = client.security.oauth_client.introspect_token(request)
    assert identity.active
    owner = identity.username
ref = owner + '/zaic26-v20-r2-final-01'
meta = {'id': ref, 'title': 'ZAIC26 v20 R2 final adapter', 'licenses': [{'name': 'other'}], 'description': 'Exact final adapter from the original completed R2 training epoch, selected for v20 G0-R evaluation. Private competition artifact. No evaluation labels or final states.'}
(upload / 'dataset-metadata.json').write_text(json.dumps(meta, indent=2) + '\n')
(root / 'create-attempt.json').write_text(json.dumps({'private': True, 'files_sha256': pins, 'selected_final_only': True}, indent=2) + '\n')
result = api.dataset_create_new(str(upload), public=False, quiet=True, convert_to_csv=False, dir_mode='skip')
(root / 'create-result.local.json').write_text(json.dumps(result.to_dict(), indent=2) + '\n')
assert not result.error
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as client:
    info = metadata(client, {'kind': 'datasets', 'ref': ref})
    assert info['isPrivate'] is True
receipt = {'ref': ref, 'private': True, 'group_sharing': 'not changed; user-controlled', 'files_sha256': pins, 'selected_final_only': True, 'source_job': 'v193-r2-original-pilot-01', 'source_version': 1, 'bytes': adapter.stat().st_size, 'eval_labels': False, 'final_states': False}
(root / 'receipt.local.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({k: v for k, v in receipt.items() if k != 'ref'}), flush=True)
