"""Collect one terminal c720 qualification run without restarting it."""
import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / p) for p in ('scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1')]
from v25_collect import authenticate
from kaggle_claims import edit_claims, observe_remote_status
from lifemate.run_io import atomic_json
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('job')
job = parser.parse_args().job
assert job in {'v27b-c720-p50-p0-01', 'v27b-c720-p50-p1-01', 'v27b-c720-p30-p0-01', 'v27b-c720-p30-p1-01', 'v27b-c720-notebook-p0-01', 'v27b-c720-p50-p0-02', 'v27b-c720-p50-p1-02', 'v27b-c720-notebook-p0-02'}
out = root / 'outputs/kaggle' / job / 'collected'
launch = out.parent / 'launch'
claim = next(c for c in load(root / 'outputs/handoff/kaggle-claims.json')['claims'] if c['job'] == job)
assert claim['account'] in load(root/'outputs/handoff/v22/LANES.json')['lanes']['M']['accounts']
assert claim['session'] == 'V27' and claim['notebook_version'] == 1
if (out / 'collection.json').exists():
    print(json.dumps({'job': job, 'status': 'ALREADY_COLLECTED'}))
    raise SystemExit
assert not out.exists(), 'Preserve partial collections; diagnose before a continuation'
review = load(root / ('outputs/handoff/v22/C/v27C-c720-rescue-plans-v28.json' if job.endswith('-02') else 'outputs/handoff/v22/C/v27C-c720-parity-plans-v279.json'))
assert review['verdict'] == 'GO'
checked = next(row for row in review['jobs'] if row['job'] == job)
assert sha(launch / 'plan.local.json') == checked['plan_sha256']
assert sha(launch / 'kernel/notebook.ipynb') == checked['notebook_sha256']
launch_review = load(root / f'outputs/handoff/v22/C/v27C-{job}-launch-v279.json')
assert launch_review['verdict'] == 'GO' and launch_review['separate_checker']
api = authenticate(root, claim['account'])
status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
if status not in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}:
    print(json.dumps({'job': job, 'status': status, 'collected': False}))
    raise SystemExit
privacy = load(launch / 'privacy.json')
assert privacy['private'] and privacy['group_editor_verified']
out.mkdir(parents=True, exist_ok=True)
pattern = r'^(install|predict)[.]log$|^(runtime|wall-result|qualification-result|input-receipt|qualified-release)[.]json$|^submission([.]traces[.]jsonl|[.]run[.]json|[.]jsonl)$|^result/jupyter_submission([.]traces[.]jsonl|[.]run[.]json|[.]jsonl)$|^executed-notebook[.]ipynb$'
cursor, seen = None, set()
while True:
    _, cursor = api.kernels_output(claim['kernel_slug'] + '/1', str(out), file_pattern=pattern,
        quiet=True, force=False, page_size=100, page_token=cursor)
    if not cursor:
        break
    assert cursor not in seen
    seen.add(cursor)
record = {'time': datetime.now().astimezone().isoformat(), 'job': job,
    'remote_status': status, 'kernel_slug': claim['kernel_slug'], 'notebook_version': 1,
    'status': 'TERMINAL_RAW_REVIEW_PENDING', 'weights_downloaded': False,
    'plan_sha256': sha(launch / 'plan.local.json'), 'notebook_sha256': sha(launch / 'kernel/notebook.ipynb'),
    'files_sha256': {str(p.relative_to(out)): sha(p) for p in out.rglob('*') if p.is_file() and p.name not in {'terminal.json', 'collection.json'}}}
atomic_json(out / 'collection.json', record)
with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30, handoff=str(root / 'outputs/handoff/v22/V27-NOW.md')) as doc:
    current = next(c for c in doc['claims'] if c['job'] == job)
    observe_remote_status(current, status, at=datetime.fromisoformat(record['time']))
    current.update(status='done', collected_at=record['time'])
print(json.dumps({'job': job, 'remote_status': status, 'files': len(record['files_sha256']), 'checker_pending': True}))
