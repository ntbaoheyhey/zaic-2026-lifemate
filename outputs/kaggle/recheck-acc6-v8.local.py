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

job = 'v8-r-acc6-gpu-recheck-01'
base = Path('outputs/kaggle') / job
assert not base.exists(), 'Do not duplicate a recheck'
old = Path('outputs/kaggle/v72-b-acc6-gpu-smoke-01/kernel')
meta = json.loads((old / 'kernel-metadata.json').read_text())
owner = meta['id'].split('/')[0]
cfg = json.loads(Path('kaggle/accounts.local.json').read_text())
directory = Path(cfg['acc6']).expanduser()
env = dict(os.environ, KAGGLE_CONFIG_DIR=str(directory), KAGGLE_API_TOKEN=(directory / 'access_token').read_text().strip())
cli = str(Path('~/.kaggle-venv/bin/kaggle').expanduser())

def call(args):
    return subprocess.run([cli, *args], env=env, capture_output=True, text=True, timeout=55)

inventory = call(['kernels', 'list', '--mine', '--page-size', '200', '--format', 'json'])
assert inventory.returncode == 0, 'Inventory failed'
items = json.loads(inventory.stdout)
assert len(items) < 200, 'Inventory needs pagination'
states = []
for item in items:
    r = call(['kernels', 'status', item['ref']])
    match = re.search(r'KernelWorkerStatus\.([A-Z]+)', r.stdout)
    assert r.returncode == 0 and match, 'Cannot establish idle account'
    states.append(match.group(1))
assert all(s in {'COMPLETE', 'ERROR', 'CANCELLED'} for s in states), 'Account busy'
quota = call(['quota', '--format', 'json'])
assert quota.returncode == 0, 'Quota failed'
gpu = next(x for x in json.loads(quota.stdout) if x['resource'] == 'GPU')
hours = float(gpu['remaining'].rstrip('h'))
assert hours >= 3 + 300 / 3600, 'Insufficient quota'
(base / 'kernel').mkdir(parents=True)
(base / 'upload').mkdir()
notebook = json.loads((old / 'notebook.ipynb').read_text())
notebook['cells'][0]['source'] = ''.join(notebook['cells'][0]['source']).replace('v72-b-acc6-gpu-smoke-01', job).splitlines(keepends=True)
source = '''import json, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
started = time.monotonic()
result = dict(prepared['config'], platform='kaggle', python=sys.version, model_loaded=False)
result['nvidia_smi_found'] = bool(shutil.which('nvidia-smi'))
result['gpu_names'] = []
if result['nvidia_smi_found']:
    probe = subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total', '--format=csv,noheader'], capture_output=True, text=True, timeout=30)
    result['nvidia_smi_returncode'] = probe.returncode
    if probe.returncode == 0:
        result['gpu_names'] = [line.split(',')[0].strip() for line in probe.stdout.splitlines() if line.strip()]
try:
    import torch
    result.update(torch_cuda_available=torch.cuda.is_available(), torch_cuda_device_count=torch.cuda.device_count(), torch_version=torch.__version__)
except Exception as error:
    result['torch_probe_error'] = type(error).__name__
try:
    with urllib.request.urlopen('https://pypi.org/pypi/pip/json', timeout=20) as response:
        result['internet_ok'] = response.status == 200
except Exception as error:
    result.update(internet_ok=False, internet_error=type(error).__name__)
result['gpu_count'] = len(result['gpu_names'])
passed = result['gpu_count'] == 2 and all('T4' in name for name in result['gpu_names']) and result['internet_ok'] and result.get('torch_cuda_available', False) and result.get('torch_cuda_device_count') == 2
result.update(status='complete' if passed else 'failed', elapsed_seconds=time.monotonic()-started)
(WORK / 'account-smoke.json').write_text(json.dumps(result, indent=2) + '\\n')
print(json.dumps(result), flush=True)
assert passed, 'GPU or Internet diagnostic failed; inspect account-smoke.json'
'''
notebook['cells'][1]['source'] = source.splitlines(keepends=True)
for cell in notebook['cells']:
    cell['execution_count'] = None
    cell['outputs'] = []
atomic_write(base / 'kernel/notebook.ipynb', notebook)
meta.update(id=owner + '/notebook-zaic26-' + job, title='[Notebook]ZAIC26_' + job.replace('-', '_'), enable_gpu=True, enable_internet=True, is_private=True)
atomic_write(base / 'kernel/kernel-metadata.json', meta)
report = preflight(base / 'kernel/notebook.ipynb', base / 'upload')
atomic_write(base / 'preflight.json', report)
atomic_write(base / 'quota-before.local.json', json.loads(quota.stdout))
atomic_write(base / 'inventory-summary.json', {'account': 'acc6', 'checked_at': now(), 'states': states})
with edit_claims() as document:
    assert not any(c.get('account') == 'acc6' and c.get('status') in {'claimed', 'running'} for c in document['claims']), 'Busy claim'
    assert len({c['account'] for c in document['claims'] if c.get('session') == 'R' and c.get('status') in {'claimed', 'running'}}) < 4, 'R account limit'
    assert not any(c.get('job') == job for c in document['claims']), 'Duplicate claim'
    document['claims'].append(dict(account='acc6', session='R', job=job, kernel_slug=meta['id'].split('/')[-1], status='claimed', claimed_at=now(), expected_end=(datetime.now().astimezone()+timedelta(minutes=20)).isoformat(timespec='seconds'), gpu_hours_estimate=300/3600, diagnostic_only=True, note='User explicitly requested acc6 recheck; preserve unavailable block until this private GPU diagnostic passes; no model.'))

def stage(state):
    assert not state['user_paused']
    assert not any(j['id'] == job for j in state['kaggle_jobs'])
    state['kaggle_jobs'].append(dict(id=job, account='acc6', session='R', slug=meta['id'].split('/')[-1], status='SUBMITTING', created_at=now(), private=True, preflight_layouts_passed=4, notebook_sha256=report['notebook_sha256'], model_run=False, gpu_budget_seconds=300))
    return state

update_state('outputs/train-state.json', stage)
push = call(['kernels', 'push', '-p', str(base / 'kernel'), '--accelerator', 'NvidiaTeslaT4', '--timeout', '300'])
(base / 'push.local.log').write_text(push.stdout + push.stderr)
accepted = push.returncode == 0 and 'successfully pushed' in push.stdout.lower()
with edit_claims() as document:
    claim = next(c for c in document['claims'] if c.get('job') == job)
    claim.update(status='running' if accepted else 'failed', submitted_at=now(), submit_exit=push.returncode)

def record(state):
    entry = next(j for j in state['kaggle_jobs'] if j['id'] == job)
    entry.update(status='QUEUED' if accepted else 'SUBMIT-FAILED', submitted_at=now(), next_status_after=(datetime.now().astimezone()+timedelta(minutes=15)).isoformat(timespec='seconds'))
    if accepted:
        state.setdefault('share_actions', []).append(dict(account='acc6', job=job, private=True, kernel_url='https://www.kaggle.com/code/' + meta['id'], action='Share group Zalo AI Challenge 2026 quyền xem, giữ private', created_at=now()))
    return state

update_state('outputs/train-state.json', record)
print(json.dumps(dict(job=job, accepted=accepted, cli_returncode=push.returncode, preflight=4, remaining_hours=hours, budget_seconds=300, private=True)))
