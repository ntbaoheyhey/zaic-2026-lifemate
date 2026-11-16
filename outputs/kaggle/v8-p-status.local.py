import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
from autopilot_state import atomic_write, now, update_state
from kaggle_claims import edit_claims

state_path = Path('outputs/autopilot-state.json')
state = json.loads(state_path.read_text())
accounts = json.loads(Path('kaggle/accounts.local.json').read_text())
claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
for claim in claims:
    if claim.get('session') != 'P' or claim.get('status') != 'running':
        continue
    job = next(j for j in state['kaggle_jobs'] if j['id'] == claim['job'])
    after = job.get('next_status_after')
    if after and dt.datetime.now().astimezone() < dt.datetime.fromisoformat(after):
        print(json.dumps({'job': job['id'], 'account': claim['account'], 'status': 'NOT-DUE', 'next_status_after': after}))
        continue
    root = Path('outputs/kaggle') / job['id']
    metadata = json.loads((root / 'kernel/kernel-metadata.json').read_text())
    cred = Path(accounts[claim['account']]).expanduser()
    env = dict(os.environ, KAGGLE_CONFIG_DIR=str(cred), KAGGLE_API_TOKEN=(cred / 'access_token').read_text().strip())
    result = subprocess.run([str(Path('~/.kaggle-venv/bin/kaggle').expanduser()), 'kernels', 'status', metadata['id']], env=env, capture_output=True, text=True, timeout=60)
    stamp = now()
    path = root / ('status-' + stamp.replace(':', '') + '.local.json')
    atomic_write(path, {'at': stamp, 'exit': result.returncode, 'stdout': result.stdout, 'stderr': result.stderr})
    path.chmod(0o600)
    match = re.search(r'KernelWorkerStatus\.([A-Z_]+)', result.stdout)
    remote = match.group(1) if result.returncode == 0 and match else 'UNKNOWN'
    next_after = (dt.datetime.fromisoformat(stamp) + dt.timedelta(minutes=10)).isoformat(timespec='seconds')
    with edit_claims(handoff='research/lifemate/HANDOFF.md') as document:
        current = next(c for c in document['claims'] if c['job'] == claim['job'] and c['account'] == claim['account'] and c.get('claimed_at') == claim['claimed_at'])
        assert current['session'] == 'P'
        current.update(last_verified_at=stamp, last_remote_status=remote)
    def update(current):
        entry = next(j for j in current['kaggle_jobs'] if j['id'] == job['id'])
        entry.update(status=remote, last_status_at=stamp, next_status_after=next_after)
        return current
    update_state(state_path, update)
    print(json.dumps({'job': job['id'], 'account': claim['account'], 'status': remote, 'checked_at': stamp}), flush=True)
