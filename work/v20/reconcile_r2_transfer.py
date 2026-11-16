import hashlib
import json
import os
import sys
from pathlib import Path

root = Path('work/v20/r2-input-transfer')
receipt = root / 'receipt.local.json'
assert not receipt.exists()
folder = Path(json.loads(Path('kaggle/accounts.local.json').read_text())['acc4']).expanduser()
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
from kagglesdk import KaggleClient

sys.path.insert(0, 'outputs/kaggle/group-sharing-20261105-01')
from share_records import metadata

api = KaggleApi()
api.authenticate()
meta = json.loads((root / 'upload/dataset-metadata.json').read_text())
ref = meta['id']
assert json.loads(api.dataset_status(ref, format='json'))['status'] == 'ready'
with KaggleClient(api_token=os.environ['KAGGLE_API_TOKEN']) as client:
    info = metadata(client, {'kind': 'datasets', 'ref': ref})
    assert info['isPrivate'] is True
pins = json.loads((root / 'create-attempt.json').read_text())['files_sha256']
for name, expected in pins.items():
    with (root / 'upload' / name).open('rb') as stream:
        assert hashlib.file_digest(stream, 'sha256').hexdigest() == expected
r = dict(ref=ref, private=True, group_sharing='not changed; user-controlled',
         files_sha256=pins, selected_final_only=True,
         source_job='v193-r2-original-pilot-01', source_version=1,
         bytes=(root / 'upload/adapter_model.safetensors').stat().st_size,
         eval_labels=False, final_states=False, reconciled_existing_create=True)
receipt.write_text(json.dumps(r, indent=2) + '\n')
print(json.dumps({k: v for k, v in r.items() if k != 'ref'}))
