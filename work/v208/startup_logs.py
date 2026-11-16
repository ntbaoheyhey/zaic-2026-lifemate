"""Read a bounded snapshot from each owned private run's live log stream."""
import concurrent.futures
import datetime
import json
import time
from pathlib import Path

import requests

mapping = json.loads(Path('kaggle/accounts.local.json').read_text())
claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']


def check(job):
    claim = next(c for c in claims if c['job'] == job)
    owner, slug = claim['kernel_slug'].split('/')
    token = (Path(mapping[claim['account']]).expanduser() / 'access_token').read_text().strip()
    out = Path('work/v208/startup')
    out.mkdir(exist_ok=True)
    row = {'job': job, 'account': claim['account'], 'time': datetime.datetime.now().astimezone().isoformat()}
    chunks = []
    try:
        with requests.post(
            'https://api.kaggle.com/v1/kernels.KernelsApiService/GetKernelSessionLogsStream',
            headers={'Authorization': 'Bearer ' + token},
            json={'userName': owner, 'kernelSlug': slug, 'versionLabel': '1', 'waitForLogsUrlSeconds': 5},
            stream=True, timeout=(10, 8),
        ) as response:
            row.update(http_status=response.status_code, content_type=response.headers.get('Content-Type'))
            response.raise_for_status()
            start = time.monotonic()
            try:
                for chunk in response.iter_content(chunk_size=1024):
                    chunks.append(chunk)
                    if sum(map(len, chunks)) >= 300000 or time.monotonic() - start > 12:
                        break
            except requests.RequestException as error:
                row['stream_end'] = type(error).__name__
        data = b''.join(chunks)
        (out / (job + '.log')).write_bytes(data)
        row['bytes'] = len(data)
    except requests.RequestException as error:
        row['error'] = type(error).__name__
    (out / (job + '.json')).write_text(json.dumps(row, indent=2) + '\n')
    return row


with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    for result in pool.map(check, ['v20-f1-b-01', 'v20-f2-b-01', 'v20-g1-b-01']):
        print(json.dumps(result), flush=True)
