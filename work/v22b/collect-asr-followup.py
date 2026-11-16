"""Collect terminal B4/B5 evidence and metadata; retain every model tensor on Kaggle."""
import datetime
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, '.worktrees/ship/scripts')
from kaggle_claims import edit_claims

job = sys.argv[1]
assert job.startswith(('v22b-asr-crossfit-', 'v22b-asr-final-'))
claim = next(c for c in json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims'] if c['job'] == job)
assert claim['session'] == 'V22B'
out = Path('outputs/kaggle') / job / 'collected'
if (out / 'collection.json').exists():
    print((out / 'collection.json').read_text())
    raise SystemExit(0)
assert claim['status'] in {'claimed', 'running'}, 'Historical result must not be collected again'
folder = Path(json.loads(Path('kaggle/accounts.local.json').read_text())[claim['account']]).expanduser()
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api = KaggleApi()
api.authenticate()
status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
if status not in {'COMPLETE', 'ERROR'}:
    print(json.dumps({'job':job, 'status':status, 'collected':False}))
    raise SystemExit(0)
privacy = json.loads((out.parent / 'launch/privacy.json').read_text())
assert privacy['verified_private'] and privacy['group_editor_verified']
out.mkdir(exist_ok=True)
pattern = r'^(asr-followup/(recipe|processes)[.]json|asr-followup/(fold[01]|final)/(identity|best|complete|metrics|budget-stop|smoke|epoch-[0-9]+-transcripts)[.]jsonl?|asr-followup/[^/]+[.]log|asr-followup/export/[^/]+[.](json|jinja|txt)|asr-followup/public-sanity/[^/]+[.]jsonl?|wall-result[.]json)$'
files, cursor = api.kernels_output(claim['kernel_slug'] + '/1', str(out),
    file_pattern=pattern, force=False, quiet=True, page_size=100)
assert not cursor
quota = api.quota_view().gpu_quota
assert quota.time_reserved.total_seconds() == 0
remaining = (quota.total_time_allowed - quota.time_used).total_seconds() / 3600
actual = claim['quota_at_claim'] - remaining
assert actual >= 0
now = datetime.datetime.now().astimezone().isoformat()
receipt = {'time':now, 'job':job, 'account':claim['account'], 'remote_status':status,
    'gpu_hours_actual':actual, 'physical_gpu_hours_actual':2*actual,
    'quota_remaining_after':remaining, 'physical_gpu_hour_cap':claim['physical_gpu_hour_cap'],
    'physical_cap_pass':2*actual <= claim['physical_gpu_hour_cap'],
    'model_weights_downloaded':False,
    'files':[str(Path(p).relative_to(out)) for p in files]}
(out / 'collection.json').write_text(json.dumps(receipt, indent=2) + '\n')
with edit_claims(handoff='outputs/handoff/v22/B-NOW.md') as document:
    current = next(c for c in document['claims'] if c['job'] == job)
    current.update(status='done', last_remote_status=status, last_verified_at=now,
        collected_at=now, gpu_hours_actual=actual, physical_gpu_hours_actual=2*actual,
        quota_remaining_after=remaining)
print(json.dumps({k:v for k,v in receipt.items() if k != 'files'}))
