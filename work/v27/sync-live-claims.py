"""Persist a read-only live snapshot without reopening newer terminal claims."""
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from kaggle_claims import edit_claims, observe_remote_status

rows = json.loads((root / 'work/v27/live-vk/summary.json').read_text())
with edit_claims(root / 'outputs/handoff/kaggle-claims.json', timeout=30,
                 handoff=str(root / 'outputs/handoff/v22/V27-NOW.md')) as document:
    for row in rows:
        observed = datetime.fromisoformat(row['time'])
        for job in row['jobs']:
            claim = next(c for c in document['claims'] if c['job'] == job['job'])
            prior = claim.get('last_verified_at')
            if claim['status'] != 'running' or (prior and observed < datetime.fromisoformat(prior)):
                continue
            observe_remote_status(claim, job['status'], at=observed)
    pending = [{k: c.get(k) for k in ('job', 'account', 'last_remote_status', 'last_verified_at')}
               for c in document['claims'] if c['status'] == 'running'
               and c.get('last_remote_status') in {'COMPLETE', 'ERROR', 'CANCELLED'}]
print(json.dumps({'status': 'SNAPSHOT_SYNCED', 'pending_terminal_collections': pending}))
