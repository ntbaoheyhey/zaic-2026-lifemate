"""Collect due lane A jobs, then deliver only collected accounts to lane D."""

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path[:0] = ['.worktrees/train/scripts', '.worktrees/train/src']
from autopilot_state import locked
from lifemate.run_io import atomic_json
from v22_collect import collect
from v24_session_stop import stop

repo = Path.cwd()
bus = repo / 'outputs/handoff/v22'
claims_path = repo / 'outputs/handoff/kaggle-claims.json'
rows = []
stop_receipt = bus / 'v24A-f4syn-c-session-control.json'
if stop_receipt.exists():
    try:
        print(json.dumps({'deadline_guard': stop(repo, stop_receipt)}), flush=True)
    except Exception as error:
        print(json.dumps({'deadline_guard_error': type(error).__name__,
                          'message': str(error)[:200]}), flush=True)
for claim in json.loads(claims_path.read_text())['claims']:
    if claim.get('session') not in {'V23A', 'V24A'} or claim.get('status') not in {'running', 'claimed'}:
        continue
    try:
        result = collect(repo, claim['job'])
        result.pop('files_sha256', None)
    except Exception as error:
        result = {'job': claim['job'], 'error': type(error).__name__, 'message': str(error)[:200]}
    rows.append(result)
    print(json.dumps(result), flush=True)
atomic_json(bus / 'v24A-live-status.json', rows)

path = bus / 'A2D.json'
with locked(path):
    handoff = json.loads(path.read_text())
    claims = json.loads(claims_path.read_text())['claims']
    pending = []
    changed = False
    for release in handoff.get('pending_releases', []):
        job, account = release['after_collection_of'], release['account']
        claim = next(c for c in claims if c['job'] == job)
        assert claim['account'] == account and claim['session'] in {'V23A', 'V24A'}
        receipt = repo / 'outputs/kaggle' / job / 'collected/collection.json'
        busy = any(c['account'] == account and c.get('status') in {'running', 'claimed'} for c in claims)
        if not receipt.exists() or claim['status'] not in {'done', 'failed'} or busy:
            pending.append(release)
            continue
        evidence = json.loads(receipt.read_text())
        assert evidence['job'] == job and evidence['weights_downloaded'] is False
        assert evidence['remote_status'] in {'COMPLETE', 'ERROR', 'CANCELLED', 'CANCEL_ACKNOWLEDGED'}
        if not any(r['account'] == account for r in handoff.get('released_to_D', [])):
            record = {'account': account, 'time': datetime.now().astimezone().isoformat(),
                      'after_collection_of': job, 'collection_receipt': str(receipt.relative_to(repo))}
            handoff.setdefault('released_to_D', []).append(record)
            print(json.dumps({'released_to_D': record}), flush=True)
        changed = True
    if changed:
        handoff['pending_releases'] = pending
        handoff['updated_at'] = datetime.now().astimezone().isoformat()
        atomic_json(path, handoff)
