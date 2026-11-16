"""Collect one B release check without downloading its baked weights."""
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, '.worktrees/ship/scripts')
from kaggle_claims import edit_claims
from v22_release_qualify import compare

job = sys.argv[1]
assert job.startswith('v22b-release-cuda20-')
claim = next(c for c in json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims'] if c['job'] == job)
assert claim['session'] == 'V22B'
out = Path('outputs/kaggle') / job / 'collected'
out.mkdir(exist_ok=True)
if (out / 'collection.json').exists():
    print((out / 'collection.json').read_text())
    raise SystemExit(0)
mapping = json.loads(Path('kaggle/accounts.local.json').read_text())
folder = Path(mapping[claim['account']]).expanduser()
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api = KaggleApi()
api.authenticate()
status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
assert status == 'COMPLETE', status
pattern = r'^(parity[.]json|wall-result[.]json|(reference|release)([.](traces|run))?[.]jsonl?|.*[.]log)$'
cursor = None
while True:
    files, cursor = api.kernels_output(claim['kernel_slug'] + '/1', str(out), file_pattern=pattern, force=False, quiet=True, page_token=cursor, page_size=100)
    if not cursor:
        break
records = lambda p: [json.loads(line) for line in p.read_text().splitlines()]
pred = {arm: records(out / (arm + '.jsonl')) for arm in ('reference', 'release')}
traces = {arm: records(out / (arm + '.traces.jsonl')) for arm in pred}
ids = [r['id'] for r in pred['reference']]
result = compare(ids, pred, traces)
saved = json.loads((out / 'parity.json').read_text())
assert all(saved[k] == v for k, v in result.items()) and result['status'] == 'PASS'
plan = json.loads((Path('.worktrees/ship/kaggle/jobs') / job / 'plan.local.json').read_text())
assert saved['source_plan_sha256'] == plan['source_plan_sha256']
assert saved['reference_asr_mode'] == 'sample-batched' and saved['offline_socket_guard']
quota = api.quota_view().gpu_quota
remaining = (quota.total_time_allowed - quota.time_used - quota.time_reserved).total_seconds() / 3600
actual = claim['quota_at_claim'] - remaining
assert 0 <= actual * 2 <= claim['physical_gpu_hour_cap']
now = datetime.datetime.now().astimezone().isoformat()
receipt = dict(time=now, job=job, account=claim['account'], remote_status=status, **result,
    gpu_hours_actual=actual, physical_gpu_hours_actual=2*actual, quota_remaining_after=remaining,
    release_sha256=saved['release_sha256'], source_plan_sha256=saved['source_plan_sha256'],
    collected_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob('*.json*')})
(out / 'collection.json').write_text(json.dumps(receipt, indent=2) + '\n')
with edit_claims(handoff='outputs/handoff/v22/B-NOW.md') as doc:
    c = next(c for c in doc['claims'] if c['job'] == job)
    c.update(status='done', last_remote_status=status, last_verified_at=now, collected_at=now,
        gpu_hours_actual=actual, physical_gpu_hours_actual=2*actual, quota_remaining_after=remaining)
print(json.dumps({k:v for k,v in receipt.items() if k != 'collected_sha256'}))
