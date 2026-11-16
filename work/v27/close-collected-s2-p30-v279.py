"""Close only the saved and checked collection after a lock-timeout failure."""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
repo = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(repo / 'scripts'))
from kaggle_claims import edit_claims, observe_remote_status
job = 'v27b-s2pre-p30-p0-01'
path = repo / 'outputs/kaggle' / job / 'collected/collection.json'
raw = json.loads(path.read_text())
checked = json.loads((repo / 'outputs/handoff/v22/C' / ('v27C-' + job + '.json')).read_text())
assert checked['verdict'] == 'GO' and checked['collection_sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
assert raw['remote_status'] == 'COMPLETE'
with edit_claims(repo / 'outputs/handoff/kaggle-claims.json', timeout=30,
                 handoff=str(repo / 'outputs/handoff/v22/V27-NOW.md')) as doc:
    claim = next(row for row in doc['claims'] if row['job'] == job)
    assert claim['account'] == 'acc11' and claim['session'] == 'V27'
    observe_remote_status(claim, 'COMPLETE', at=datetime.fromisoformat(raw['time']))
    claim.update(status='done', collected_at=raw['time'])
print('Saved terminal collection synchronized under helper lock; no download or push repeated.')
