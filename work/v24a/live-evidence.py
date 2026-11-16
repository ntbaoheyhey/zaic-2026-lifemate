"""Read bounded, non-tensor live evidence without marking a job collected."""
import argparse
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

import requests
from kagglesdk import KaggleClient
from kagglesdk.kernels.types.kernels_api_service import (
    ApiGetKernelRequest,
    ApiListKernelSessionOutputRequest,
)

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('job')
a = p.parse_args()
claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
claim = next(c for c in claims if c['job'] == a.job)
assert claim['session'] in {'V23A', 'V24A'} and Path(a.job).name == a.job
mapping = json.loads(Path('kaggle/accounts.local.json').read_text())
token = (Path(mapping[claim['account']]).expanduser() / 'access_token').read_text().strip()
stamp = datetime.now().astimezone()
root = Path('work/v24a/live-evidence') / a.job / stamp.strftime('%Y%m%d-%H%M%S')
root.mkdir(parents=True, exist_ok=False)
owner, slug = claim['kernel_slug'].split('/')
allowed = re.compile(
    r'^(wall-result[.]json|fit/(latest|pilot-verdict|evaluation-monitor|training-finished)[.]json'
    r'|fit/parent-evaluation/(A152|H20|SYNTH_HOLD)[.]summary[.]json'
    r'|fit/evaluation/c[0-9]+/(A152|H20|SYNTH_HOLD)[.]summary[.]json)$'
)
inventory = {}
with KaggleClient(api_token=token) as client:
    api = client.kernels.kernels_api_client
    req = ApiGetKernelRequest()
    req.user_name, req.kernel_slug = owner, slug
    meta = api.get_kernel(req).metadata.to_dict()
    assert meta.get('ref') == claim['kernel_slug']
    assert meta.get('currentVersionNumber') == claim['notebook_version']
    cursor, seen = None, set()
    for _ in range(100):
        req = ApiListKernelSessionOutputRequest()
        req.user_name, req.kernel_slug = owner, slug
        req.version_label = 'v' + str(claim['notebook_version'])
        req.page_size, req.page_token = 100, cursor
        response = api.list_kernel_session_output(req)
        for item in response.files or []:
            if allowed.fullmatch(item.file_name):
                inventory[item.file_name] = item.url
        cursor = response.next_page_token
        if not cursor:
            break
        assert cursor not in seen
        seen.add(cursor)
    else:
        raise RuntimeError('Incomplete live output pagination')

records, values = {}, {}
for name, url in sorted(inventory.items()):
    with requests.get(url, stream=True, timeout=(10, 20)) as response:
        if response.status_code != 200:
            raise RuntimeError('Live evidence HTTP ' + str(response.status_code))
        chunks, count = [], 0
        for chunk in response.iter_content(65536):
            count += len(chunk)
            if count > 2 * 1024 * 1024:
                raise ValueError('Refuse oversized JSON evidence')
            chunks.append(chunk)
        data = b''.join(chunks)
    value = json.loads(data)
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    records[name] = hashlib.sha256(data).hexdigest()
    values[name] = value

receipt = {'time': stamp.isoformat(), 'job': a.job,
           'notebook_version': claim['notebook_version'],
           'scope': 'Authenticated mutable live evidence; terminal collection still required',
           'weights_downloaded': False, 'files_sha256': records}
(root / 'snapshot.json').write_text(json.dumps(receipt, indent=2) + '\n')
pilot = values.get('fit/pilot-verdict.json', {})
print(json.dumps({'job': a.job, 'snapshot': str(root / 'snapshot.json'),
                  'files': len(records), 'latest': values.get('fit/latest.json'),
                  'pilot': pilot, 'finished': values.get('fit/training-finished.json'),
                  'wall_result': values.get('wall-result.json')}), flush=True)
