"""On-demand status/download helper for this CUDA session; never schedules work."""
import csv
import datetime as dt
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path.cwd()
STATE = ROOT / 'outputs/cuda-state.json'
CLI = str(Path('~/.kaggle-venv/bin/kaggle').expanduser())
TZ = dt.timezone(dt.timedelta(hours=7))


def save(path, value):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n')
    tmp.replace(path)


def poll(job_id):
    state = json.loads(STATE.read_text())
    job = next(j for j in state['running_jobs'] if j['id'] == job_id)
    now = dt.datetime.now(TZ)
    due = dt.datetime.fromisoformat(job['next_status_after'])
    if now < due:
        print(job_id, 'not due until', due.isoformat(), flush=True)
        return
    account = job['account']
    assert account in {'acc1', 'acc2', 'acc3', 'acc4', 'acc5'}
    mapping = json.loads((ROOT / 'kaggle/accounts.local.json').read_text())
    env = os.environ.copy()
    env['KAGGLE_API_TOKEN'] = (Path(mapping[account]).expanduser() / 'access_token').read_text().strip()
    base = ROOT / 'outputs/kaggle' / job_id
    meta = json.loads((base / 'kernel/kernel-metadata.json').read_text())
    result = subprocess.run([CLI, 'kernels', 'status', meta['id']], env=env, capture_output=True, text=True, check=True)
    match = re.search(r'KernelWorkerStatus\.(\w+)', result.stdout)
    if not match:
        raise RuntimeError('Unrecognized kernel status; inspect privately')
    status = match[1]
    job.update(status=status.lower(), last_status_at=now.isoformat(), next_status_after=(now + dt.timedelta(minutes=10)).isoformat())
    state['updated'] = now.isoformat()
    save(STATE, state)
    print(account, job_id, status, 'at', now.isoformat(), flush=True)
    if status not in {'ERROR', 'COMPLETE', 'CANCEL_ACKNOWLEDGED'}:
        return
    destination = base / 'results'
    if destination.exists():
        raise RuntimeError('Preserve existing results; terminal output may already be downloaded')
    result = subprocess.run([CLI, 'kernels', 'output', meta['id'], '-p', str(destination), '--quiet'], env=env, capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError('Output download failed; preserve partial files for inspection')
    print('download complete:', destination.relative_to(ROOT), flush=True)
    result = subprocess.run([CLI, 'quota', '--csv'], env=env, capture_output=True, text=True, check=True)
    gpu = next(row for row in csv.DictReader(io.StringIO(result.stdout)) if row['resource'] == 'GPU')
    state = json.loads(STATE.read_text())
    state['accounts'][account].update(gpu_hours_used=float(gpu['used'].removesuffix('h')), gpu_hours_remaining=float(gpu['remaining'].removesuffix('h')), gpu_hours_total=float(gpu['total'].removesuffix('h')), quota_refresh_at=gpu['refreshAt'])
    save(STATE, state)
    print(account, 'GPU hours used', gpu['used'], 'remaining', gpu['remaining'], flush=True)


if __name__ == '__main__':
    if len(sys.argv) == 2:
        poll(sys.argv[1])
    else:
        state = json.loads(STATE.read_text())
        now = dt.datetime.now(TZ)
        due = [j['id'] for j in state['running_jobs'] if now >= dt.datetime.fromisoformat(j['next_status_after'])]
        for job_id in due:
            poll(job_id)
        if not due:
            print('No status checks due; no network call made.')
