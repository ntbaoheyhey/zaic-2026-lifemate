import concurrent.futures
import datetime
import json
import os
from pathlib import Path

from kagglesdk import KaggleClient
from kagglesdk.kernels.types.kernels_api_service import ApiGetKernelRequest

mapping = json.loads(Path('kaggle/accounts.local.json').read_text())
refs = [
    json.loads(Path('outputs/handoff/v22/A2B.json').read_text())['provisional_llm']['kernel_slug'],
    json.loads(Path('outputs/kaggle/group-sharing-20261105-01/records/acc5/kernels-notebook-zaic26-v7-b-asr2-epoch-01.json').read_text())['ref'],
]

def check(account, ref):
    token = (Path(mapping[account]).expanduser() / 'access_token').read_text().strip()
    with KaggleClient(api_token=token) as client:
        try:
            owner, slug = ref.split('/')
            meta = client.kernels.kernels_api_client.get_kernel(
                ApiGetKernelRequest.from_dict({'userName': owner, 'kernelSlug': slug})
            ).metadata
            return {'account': account, 'source': ref, 'readable': True, 'private': meta.is_private}
        except Exception as error:
            return {'account': account, 'source': ref, 'readable': False,
                    'status': getattr(getattr(error, 'response', None), 'status_code', None)}

with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    rows = list(pool.map(lambda x: check(*x), [(a, r) for a in ('acc11', 'acc20') for r in refs]))
for row in rows:
    print(json.dumps(row), flush=True)
Path('work/v22b/source-access-inspection.json').write_text(json.dumps(rows, indent=2))

