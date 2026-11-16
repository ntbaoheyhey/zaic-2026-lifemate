import json
import os
import re
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

from autopilot_state import atomic_write, now, update_state
from kaggle_claims import edit_claims

job = 'v8-r-asrctx-s2-01'
base = Path('outputs/kaggle') / job
account = 'acc6'
accounts = json.loads(Path('kaggle/accounts.local.json').read_text())
directory = Path(accounts[account]).expanduser()
env = dict(os.environ, KAGGLE_CONFIG_DIR=str(directory), KAGGLE_API_TOKEN=(directory / 'access_token').read_text().strip())
cli = str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
owner = json.loads(Path('outputs/kaggle/v8-r-acc6-gpu-recheck-01/kernel/kernel-metadata.json').read_text())['id'].split('/')[0]

def call(args, timeout=55):
    return subprocess.run([cli, *args], env=env, capture_output=True, text=True, timeout=timeout)

assert not (base / 'dataset-create.local.log').exists(), 'Check previous submission, never create duplicates'
inventory = call(['kernels', 'list', '--mine', '--page-size', '200', '--format', 'json'])
assert inventory.returncode == 0
items = json.loads(inventory.stdout)
assert len(items) < 200 and not any(job in item['ref'] for item in items)
remote_statuses = []
for item in items:
    r = call(['kernels', 'status', item['ref']])
    m = re.search(r'KernelWorkerStatus\.([A-Z]+)', r.stdout)
    assert r.returncode == 0 and m
    remote_statuses.append(m.group(1))
assert all(s in {'COMPLETE', 'ERROR', 'CANCELLED'} for s in remote_statuses), 'Account busy'
quota = call(['quota', '--format', 'json'])
assert quota.returncode == 0
remaining = float(next(x for x in json.loads(quota.stdout) if x['resource'] == 'GPU')['remaining'].rstrip('h'))
assert remaining >= 3.25
atomic_write(base / 'quota-selected.local.json', json.loads(quota.stdout))
with edit_claims() as document:
    own = [c for c in document['claims'] if c.get('job') == job and c.get('session') == 'R']
    assert len(own) == 1 and own[0]['status'] == 'claimed'
    assert not any(c is not own[0] and c.get('account') == account and c.get('status') in {'claimed', 'running', 'unavailable'} for c in document['claims'])
    blocked = {c['account'] for c in document['claims'] if c is not own[0] and c.get('status') in {'claimed', 'running', 'unavailable'}}
    readings = {}
    for name in accounts:
        q = json.loads((base / 'audit-resume' / (name + '-quota.local.json')).read_text())
        readings[name] = float(next(x for x in q['quota'] if x['resource'] == 'GPU')['remaining'].rstrip('h'))
    readings[account] = remaining
    assert account == max((name for name in accounts if name not in blocked), key=lambda name: readings[name]), 'A higher quota account is available'
    own[0].update(previous_account=own[0].get('previous_account', own[0]['account']), account=account, kernel_slug='notebook-zaic26-' + job, claimed_at=now(), expected_end=(datetime.now().astimezone()+timedelta(minutes=45)).isoformat(timespec='seconds'), gpu_hours_estimate=0.25, gpu_hours_before=remaining, quota_before_hours=remaining, note='Acc6 restored by verified GPU smoke; highest eligible fresh quota. Reassigned unpushed acc5 reservation, private ASR context smoke2, preflight4 PASS.')

tracked = Path('kaggle/jobs') / job
for filename, destination in [('kernel-metadata.json', base / 'kernel'), ('dataset-metadata.json', base / 'upload')]:
    metadata = json.loads((tracked / filename).read_text().replace('<KAGGLE_OWNER>', owner))
    atomic_write(destination / filename, metadata)
meta = json.loads((base / 'kernel/kernel-metadata.json').read_text())
preflight = json.loads((base / 'preflight.json').read_text())
head = subprocess.run(['git', 'rev-parse', 'HEAD'],capture_output=True,text=True,check=True).stdout.strip()

def stage(state):
    assert not state['user_paused']
    entries = [j for j in state['kaggle_jobs'] if j['id'] == job]
    assert len(entries) == 1 and entries[0]['status'] == 'PREPARED-NOT-PUSHED'
    entries[0].update(account=account, session='R', slug=meta['id'].split('/')[-1], status='DATASET-UPLOADING', staged_at=now(), private=True, preflight_layouts_passed=4, notebook_sha256=preflight['notebook_sha256'], model_run=True, gpu_budget_seconds=900, source_commit=head, partition='train-heldout', samples=2, paired_arms=['asr2', 'asr2-context'], gpu_hours_before=remaining)
    return state

update_state('outputs/train-state.json', stage)
r = call(['datasets', 'create', '-p', str(base / 'upload'), '--quiet'], timeout=1800)
(base / 'dataset-create.local.log').write_text(r.stdout+r.stderr)
print(json.dumps({'job': job, 'account': account, 'dataset_create_exit': r.returncode, 'private': True}), flush=True)
if r.returncode != 0:
    raise SystemExit('Dataset creation failed; preserve claim and inspect local receipt before retry')
dataset = json.loads((base / 'upload/dataset-metadata.json').read_text())['id']
r = call(['datasets', 'status', dataset, '--format', 'json'])
(base / 'dataset-status.local.log').write_text(r.stdout+r.stderr)
assert r.returncode == 0
print('dataset_status',r.stdout.strip(),flush=True)
