"""Read c720 training resource metadata through an A-owned account."""
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / p) for p in ('scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1', 'outputs/kaggle/group-sharing-20261105-01')]
from share_records import metadata
from v25_collect import authenticate

load = lambda p: json.loads(p.read_text())
account = 'acc4'
assert account in load(root / 'outputs/handoff/v22/LANES.json')['lanes']['A']['accounts']
job = 'v26a-g1d-final-01'
claim = next(c for c in load(root / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
assert claim['notebook_version'] == 1
target = root / 'outputs/release/v27-g1d-c720/training-resources-v279.json'
assert not target.exists()
api = authenticate(root, account)
with api.build_kaggle_client() as client:
    kernel = metadata(client, {'kind': 'kernels', 'ref': claim['kernel_slug']})
    assert kernel['isPrivate'] and kernel['currentVersionNumber'] == 1
    resources = []
    for kind, key in [('datasets', 'datasetDataSources'), ('kernels', 'kernelDataSources')]:
        for ref in kernel[key]:
            item = metadata(client, {'kind': kind, 'ref': ref})
            assert item['isPrivate'] and item['currentVersionNumber'] == 1
            resources.append({'kind': kind, 'ref': ref, 'metadata': item})
record = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'job': job,
          'observing_account': account, 'kernel': kernel, 'resources': resources,
          'claims_written': False, 'B_files_written': False}
target.write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({'job': job, 'version': 1, 'resources': len(resources), 'private': True}))
