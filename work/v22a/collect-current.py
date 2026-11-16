"""Collect only V22A small evidence; tensors remain on Kaggle."""
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from kaggle_claims import edit_claims

job = sys.argv[1]
force = '--force' in sys.argv[2:]
claims_path = Path('outputs/handoff/kaggle-claims.json')
claim = next(c for c in json.loads(claims_path.read_text())['claims'] if c['job'] == job)
assert claim['session'] == 'V22A'
out = Path('outputs/kaggle') / job / 'collected'
receipt = out / 'collection.json'
if receipt.exists():
    print(json.dumps({'job': job, 'status': 'ALREADY_COLLECTED'}))
    raise SystemExit(0)
now = datetime.datetime.now().astimezone()
if not force and claim.get('next_status_after') and now < datetime.datetime.fromisoformat(claim['next_status_after']):
    print(json.dumps({'job': job, 'status': 'WAIT_UNTIL_DUE', 'next_status_after': claim['next_status_after']}))
    raise SystemExit(0)
mapping = json.loads(Path('kaggle/accounts.local.json').read_text())
folder = Path(mapping[claim['account']]).expanduser()
os.environ['KAGGLE_CONFIG_DIR'] = str(folder)
os.environ['KAGGLE_API_TOKEN'] = (folder / 'access_token').read_text().strip()
from kaggle.api.kaggle_api_extended import KaggleApi
api = KaggleApi()
api.authenticate()
status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
stamp = datetime.datetime.now().astimezone()
row = {'job': job, 'account': claim['account'], 'time': stamp.isoformat(), 'remote_status': status}
terminal = status in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}
if terminal:
    out.mkdir(parents=True, exist_ok=True)
    pattern = r'^(?!v22-plan)(?!.*attempts/).*[.](?:json|jsonl|log)$'
    token = None
    seen = set()
    while True:
        files, token = api.kernels_output(claim['kernel_slug'] + '/' + str(claim['notebook_version']), str(out), file_pattern=pattern, quiet=True, force=False, page_size=100, page_token=token)
        if not token:
            break
        assert token not in seen, 'Collection pagination did not advance'
        seen.add(token)
    q = api.quota_view().gpu_quota
    remaining = (q.total_time_allowed - q.time_used - q.time_reserved).total_seconds() / 3600
    actual = claim['quota_at_claim'] - remaining
    assert actual >= 0 and q.time_reserved.total_seconds() == 0
    row.update(gpu_hours_actual=actual, physical_gpu_hours=2 * actual, quota_remaining_after=remaining, weights_downloaded=False,
        files_sha256={str(p.relative_to(out)): hashlib.sha256(p.read_bytes()).hexdigest() for p in out.rglob('*') if p.is_file()})
    if 'trainer-smoke' in job:
        smoke = json.loads((out / 'smoke.json').read_text()) if (out / 'smoke.json').exists() else {'passed': False}
        row['smoke'] = smoke
        if job == 'v22a-trainer-smoke-01':
            row['diagnosis'] = 'Missing pinned ASR2 metadata: v22_prepare omitted asr/ assets from validated baseline input. No training started.'
    receipt.write_text(json.dumps(row, indent=2) + '\n')
with edit_claims(handoff='outputs/handoff/v22/A-NOW.md') as doc:
    current = next(c for c in doc['claims'] if c['job'] == job)
    assert current['session'] == 'V22A'
    current.update(last_remote_status=status, last_verified_at=stamp.isoformat(), next_status_after=(stamp + datetime.timedelta(minutes=15)).isoformat())
    if terminal:
        current.update(status='done' if status == 'COMPLETE' else 'failed', collected_at=stamp.isoformat(), gpu_hours_actual=actual, physical_gpu_hours=2 * actual, quota_remaining_after=remaining)
        if row.get('diagnosis'):
            current['note'] = row['diagnosis']
if terminal and 'trainer-smoke' in job:
    result = {'session': 'A', 'time': stamp.isoformat(), 'checkpoint': 'C2-c1178', 'arm': 'A5-smoke', 'sources_seen': row['smoke'].get('cursor', {}).get('sources_seen', 0), 'metric': 'smoke_pass', 'value': row['smoke']['passed'], 'timeouts': None, 'empty': None, 'asr': 'ASR2', 'watchdog': 50, 'job': job, 'physical_gpu_hours': 2 * actual, 'diagnosis': row.get('diagnosis')}
    with Path('outputs/handoff/v22/RESULTS.jsonl').open('a') as handle:
        handle.write(json.dumps(result) + '\n')
print(json.dumps({k: v for k, v in row.items() if k != 'files_sha256'}), flush=True)
