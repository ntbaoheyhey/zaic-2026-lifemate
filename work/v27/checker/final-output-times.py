"""Read Last-Modified only for hash-matched final job output receipts."""
import hashlib
import json
import sys
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests
from kagglesdk.kernels.types.kernels_api_service import ApiListKernelSessionOutputRequest

repo = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(repo / 'scripts'), str(repo / 'src'),
               str(repo / 'outputs/handoff/v22/A/g1/operations-source-v1')]
from v25_collect import authenticate
from lifemate.run_io import atomic_json

claims = json.loads((repo / 'outputs/handoff/kaggle-claims.json').read_text())['claims']
rows = []
for letter in 'abd':
    job = f'v26a-g1{letter}-final-01'
    claim = next(c for c in claims if c['job'] == job)
    assert claim['status'] == 'done' and claim['notebook_version'] == 1
    api = authenticate(repo, claim['account'])
    owner, slug = claim['kernel_slug'].split('/')
    token, seen, receipt = None, set(), None
    while True:
        request = ApiListKernelSessionOutputRequest()
        request.user_name, request.kernel_slug = owner, slug
        request.version_label, request.page_size, request.page_token = 'v1', 100, token
        with api.build_kaggle_client() as client:
            page = client.kernels.kernels_api_client.list_kernel_session_output(request)
        for file in page.files:
            if file.file_name != 'wall-result.json':
                continue
            with requests.get(file.url, timeout=30) as response:
                response.raise_for_status()
                body = response.content
                assert len(body) < 10000
                pin = hashlib.sha256(body).hexdigest()
                assert pin == hashlib.sha256((repo / 'outputs/kaggle' / job / 'collected/wall-result.json').read_bytes()).hexdigest()
                header = response.headers['Last-Modified']
                stamp = parsedate_to_datetime(header)
                assert stamp.tzinfo is not None
                receipt = {'job': job, 'file': 'wall-result.json', 'sha256': pin,
                           'bytes': len(body), 'last_modified_header': header,
                           'last_modified_utc': stamp.astimezone(timezone.utc).isoformat(),
                           'source': 'Exact completed version1 session output; bytes match retained collection',
                           'limitations': 'Worker-output publication time, not a timestamp of Kaggle COMPLETE status.'}
        token = page.next_page_token
        if not token or receipt:
            break
        assert token not in seen
        seen.add(token)
    assert receipt is not None
    rows.append(receipt)
    print(json.dumps(receipt), flush=True)
atomic_json(repo / 'work/v27/final-wave/verified-output-timestamps.json',
            {'time': datetime.now(timezone.utc).isoformat(), 'rows': rows})
