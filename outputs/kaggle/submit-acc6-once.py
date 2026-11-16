raise SystemExit("Disabled: existing active B chat owns onboarding; do not submit duplicate jobs")
import csv
import io
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from autopilot_state import atomic_write, now, update_state
from kaggle_claims import edit_claims
from kaggle_preflight import preflight

acc = 'acc6'
jid = 'v72-b-acc6-cpu-smoke-01'
base = Path('outputs/kaggle') / jid
accounts = json.loads(Path('kaggle/accounts.local.json').read_text())
env = dict(os.environ, KAGGLE_API_TOKEN=(Path(accounts[acc]).expanduser() / 'access_token').read_text().strip())
cli = str(Path('~/.kaggle-venv/bin/kaggle').expanduser())

def call(args):
    return subprocess.run([cli, *args], env=env, capture_output=True, text=True, timeout=55)

r = call(['config', 'view'])
assert r.returncode == 0
m = re.search(r'^- username: (\S+)$', r.stdout, re.M)
assert m, 'CLI username missing'
owner = m.group(1)
base.mkdir(exist_ok=True)
(base / 'upload').mkdir(exist_ok=True)
report = preflight(Path('kaggle/jobs') / jid / 'notebook.ipynb', base / 'upload')
atomic_write(base / 'preflight.json', report)

with edit_claims() as c:
    own = [x for x in c['claims'] if x.get('job') == jid and x.get('session') == 'B']
    assert len(own) == 1 and own[0]['status'] == 'claimed'
    for x in c['claims']:
        if x.get('job') == 'v72-b-acc7-cpu-smoke-01' and x.get('session') == 'B' and x.get('status') == 'claimed' and not x.get('kernel_slug'):
            x.update(status='released', released_at=now(), note='Unpushed onboarding deferred to keep this heartbeat within two active B accounts; no Kaggle job cancelled.')
    assert len({x['account'] for x in c['claims'] if x.get('session') == 'B' and x.get('status') in ['claimed', 'running']}) <= 2
    inventory = call(['kernels', 'list', '--mine', '--page-size', '100', '--csv'])
    quota = call(['quota', '--csv'])
    assert inventory.returncode == quota.returncode == 0
    (base / 'inventory-before.txt').write_text(inventory.stdout)
    (base / 'quota-before.csv').write_text(quota.stdout)
    assert not list(csv.DictReader(io.StringIO(inventory.stdout))), 'New account unexpectedly has kernels'
    gpu = next(x for x in csv.DictReader(io.StringIO(quota.stdout)) if x['resource'] == 'GPU')
    remaining = float(gpu['remaining'].rstrip('h'))
    assert remaining >= 3
    own[0].update(inventory_checked_at=now(), quota_before_hours=remaining, expected_end=(datetime.now().astimezone() + timedelta(minutes=15)).isoformat(timespec='seconds'))

local = base / 'kernel'
local.mkdir(exist_ok=True)
shutil.copy2(Path('kaggle/jobs') / jid / 'notebook.ipynb', local / 'notebook.ipynb')
meta = json.loads((Path('kaggle/jobs') / jid / 'kernel-metadata.json').read_text())
meta['id'] = meta['id'].replace('<KAGGLE_OWNER>', owner)
atomic_write(local / 'kernel-metadata.json', meta)

def staged(s):
    assert not s['user_paused']
    assert not any(j['id'] == jid for j in s['kaggle_jobs'])
    s['kaggle_jobs'].append(dict(id=jid, account=acc, slug=meta['id'].split('/')[-1], status='SUBMITTING', created_at=now(), private=True, preflight_layouts_passed=4, notebook_sha256=report['notebook_sha256'], model_run=False, gpu_budget_seconds=0))
    return s

update_state('outputs/train-state.json', staged)
r = call(['kernels', 'push', '-p', str(local)])
(base / 'push.log').write_text(r.stdout + r.stderr)
accepted = r.returncode == 0 and 'successfully pushed' in r.stdout.lower()
with edit_claims() as c:
    claim = next(x for x in c['claims'] if x.get('job') == jid and x.get('session') == 'B')
    claim.update(status='running' if accepted else 'failed', kernel_slug=meta['id'].split('/')[-1], submitted_at=now(), submit_exit=r.returncode)

def recorded(s):
    j = next(x for x in s['kaggle_jobs'] if x['id'] == jid)
    j.update(status='QUEUED' if accepted else 'SUBMIT-FAILED', submitted_at=now(), submit_exit=r.returncode, next_status_after=(datetime.now().astimezone() + timedelta(minutes=15)).isoformat(timespec='seconds'))
    if accepted:
        s.setdefault('share_actions', []).append(dict(account=acc, job=jid, kernel_url='https://www.kaggle.com/code/' + meta['id'], action='Mở Share, thêm group Zalo AI Challenge 2026 quyền xem; giữ private', private=True, created_at=now()))
    return s

update_state('outputs/train-state.json', recorded)
print(json.dumps(dict(job=jid, account=acc, accepted=accepted, exit=r.returncode, preflight=4, remaining_hours=remaining, private=True)))
