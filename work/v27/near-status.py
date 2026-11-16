"""Observe the three near-term jobs without launching or changing their execution."""
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / n) for n in ('scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1')]
from v25_collect import authenticate
from kaggle_claims import edit_claims, observe_remote_status
from lifemate.run_io import atomic_json

jobs = {'v26d-f5-a152-recovery-date-v27-01', 'v26a-g1g-final-01', 'v27b-proof1-pre-p50-p0-01'}
claims = [c for c in json.loads((root / 'outputs/handoff/kaggle-claims.json').read_text())['claims'] if c['job'] in jobs]
rows = []
for claim in claims:
    api = authenticate(root, claim['account'])
    status = str(api.kernels_status(claim['kernel_slug']).status).split('.')[-1]
    quota = api.quota_view().gpu_quota
    row = {'time': datetime.now().astimezone().isoformat(), 'job': claim['job'],
           'account': claim['account'], 'status': status,
           'quota_hours': (quota.total_time_allowed - quota.time_used - quota.time_reserved).total_seconds() / 3600}
    rows.append(row)
    print(json.dumps(row), flush=True)
with edit_claims(timeout=30, handoff='outputs/handoff/v22/V27-NOW.md') as doc:
    for row in rows:
        claim = next(c for c in doc['claims'] if c['job'] == row['job'])
        if claim['status'] == 'running':
            observe_remote_status(claim, row['status'], at=datetime.fromisoformat(row['time']))
atomic_json(root / 'work/v27/near-status-1708.json', rows)
