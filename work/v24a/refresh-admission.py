"""Collect explicitly named A claims after new admission/status evidence."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['.worktrees/train/scripts', '.worktrees/train/src']
from kaggle_claims import edit_claims
from v22_collect import collect

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--reason', required=True)
p.add_argument('jobs', nargs='+')
a = p.parse_args()
with edit_claims(handoff='outputs/handoff/v22/A-NOW.md') as doc:
    for job in a.jobs:
        claim = next(c for c in doc['claims'] if c['job'] == job)
        assert claim['session'] in {'V23A', 'V24A'}
        claim.update(next_status_after=datetime.now().astimezone().isoformat(),
                     early_poll_reason=a.reason)
for job in a.jobs:
    row = collect(Path.cwd(), job)
    row.pop('files_sha256', None)
    print(json.dumps(row), flush=True)
