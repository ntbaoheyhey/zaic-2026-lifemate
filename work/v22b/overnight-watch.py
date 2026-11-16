"""Current-task 15-minute polling and bounded collection through Saturday07:05."""
import datetime
import fcntl
import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.chdir(ROOT)
sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from autopilot_state import locked
from lifemate.run_io import atomic_json
from v22_results import append_results

module_spec = importlib.util.spec_from_file_location('collection', ROOT / 'work/v22b/collect-overnight.py')
collection = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(collection)
bus = ROOT / 'outputs/handoff/v22'
local_python = ROOT / '.venv/bin/python'
lock = open(ROOT / 'work/v22b/overnight-watch.lock', 'a')
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
lock.seek(0)
lock.truncate()
lock.write(str(os.getpid()))
lock.flush()
now = lambda: datetime.datetime.now().astimezone()
stop = datetime.datetime.fromisoformat('2026-11-14T07:05:00+07:00')
handoff = datetime.datetime.fromisoformat('2026-11-14T06:30:00+07:00')
load = collection.load

def event(kind, **fields):
    line = json.dumps({'event': kind, 'time': now().isoformat(), **fields})
    with (ROOT / 'work/v22b/overnight-events.jsonl').open('a') as stream:
        stream.write(line + '\n')
    print(line, flush=True)

def refresh_now():
    active = [c for c in load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
              if c['job'] in collection.ALLOWED and c['status'] in {'running', 'claimed'}]
    path = bus / 'B-NOW.md'
    lines = path.read_text().splitlines()
    names = [c['account'] + ':' + c['job'].removeprefix('v22b-') for c in active]
    due = min((c['next_status_after'] for c in active), default=None)
    lines[5] = 'Running: ' + (', '.join(names) if names else 'none; prescribed jobs collected; await06:30 checkpoint handoff and07:05 reset.')
    if due:
        lines[5] += '; next live check ' + due[11:16] + 'VN.'
    lines[-1] = 'Updated: ' + now().isoformat()
    path.write_text('\n'.join(lines) + '\n')

def release_training(job):
    candidate = collection.TRAIN[job][0]
    with locked(bus / 'B2A.json'):
        data = load(bus / 'B2A.json')
        record = data['v22_3'].get('overnight_best', {}).get(candidate)
        if not record or record['status'] != 'COMPLETE':
            return
        receipt = load(ROOT / 'outputs/kaggle' / job / 'collected/collection.json')
        account = receipt['account']
        if any(r['account'] == account for r in data['released_to_A']):
            return
        data['released_to_A'].append({'account': account, 'hours': receipt['quota_remaining_after'],
            'gpu_hours_remaining': receipt['quota_remaining_after'], 'released_at': now().isoformat(),
            'available_until': handoff.isoformat(),
            'reason': 'All prescribed continuation epochs collected; Friday remainder unused by B',
            'after_reset': 'Return to B reserved pool acc18-acc20', 'live_check_required_before_push': True})
        atomic_json(bus / 'B2A.json', data)
        event('TRAINING_COLLECTED_AND_ACCOUNT_RELEASED', job=job, model=candidate,
              epoch=record['epoch'], cer=record['cer'], account=account)

def snapshot(job):
    out = ROOT / 'work/v22b' / (job + '-poll.log')
    with out.open('w') as stream:
        subprocess.run([sys.executable, 'work/v22b/monitor.py', '--job', job, '--logs'],
                       stdout=stream, stderr=subprocess.STDOUT, timeout=120, check=True)
    if job == collection.CROSSFIT:
        path = ROOT / 'work/v22b' / (job + '-fields.json')
        if path.exists():
            fields = load(path)
            with locked(bus / 'B2A.json'):
                data = load(bus / 'B2A.json')
                data['v22_5']['live_progress'] = {
                    name: {k: row[k] for k in ('epoch', 'step', 'passed', 'skipped', 'elapsed', 'peak_gib') if k in row}
                    for name, row in fields.items()}
                data['v22_5']['last_progress_at'] = now().isoformat()
                atomic_json(bus / 'B2A.json', data)
        return
    if job not in collection.TRAIN:
        return
    path = ROOT / 'work/v22b' / (job + '-fields.json')
    if not path.exists():
        return
    fields = load(path)
    model, original_epoch, _ = collection.TRAIN[job]
    best = fields.get(model + ' best')
    progress = fields.get(model + ' progress', {})
    if best and best['epoch'] > original_epoch:
        assert best['clips'] == 534
        added = append_results(bus / 'RESULTS.jsonl', [collection.measurement(job, model, best)])
        if added:
            event('NEW_ASR_DEV_BEST', job=job, model=model, epoch=best['epoch'], cer=best['cer'])
    with locked(bus / 'B2A.json'):
        data = load(bus / 'B2A.json')
        data['v22_3'].setdefault('live_progress', {})[model] = {
            'job': job, 'time': now().isoformat(),
            **{k:progress[k] for k in ('epoch', 'step', 'skipped', 'elapsed', 'peak_gib') if k in progress}}
        atomic_json(bus / 'B2A.json', data)

event('WATCH_STARTED', pid=os.getpid(), stop_at=stop.isoformat())
failed = {}
while now() < stop or any(c['job'] == collection.CROSSFIT and c['status'] in {'running', 'claimed'} for c in load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']):
    claims = load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
    for claim in claims:
        job = claim['job']
        if job not in collection.ALLOWED:
            continue
        if claim['status'] not in {'running', 'claimed'}:
            if job in collection.TRAIN:
                release_training(job)
            continue
        if now() < datetime.datetime.fromisoformat(claim.get('next_status_after', claim['claimed_at'])):
            continue
        try:
            result = collection.collect(job)
            event('POLL', **result)
            if job == collection.CROSSFIT and result.get('status') == 'READY':
                event('WPM_CROSSFIT_READY', **result)
            refresh_now()
            if result.get('status') not in collection.TERMINAL and not result.get('remote_status'):
                snapshot(job)
            if job in collection.TRAIN and result.get('remote_status'):
                release_training(job)
        except Exception as error:
            failed[job] = failed.get(job, 0) + 1
            event('CHECK_FAILED', job=job, error_type=type(error).__name__, detail=str(error)[:240],
                  occurrences=failed[job])
    if all((ROOT / 'outputs/kaggle' / j / 'collected/collection.json').exists() for j in collection.PUBLIC):
        if not (bus / 'B-public-wpm.done').exists():
            output = ROOT / 'work/v22b/public-wpm-handoff.log'
            with output.open('a') as stream:
                code = subprocess.run([str(local_python), 'work/v22b/handoff-wpm-public.py'],
                    stdout=stream, stderr=subprocess.STDOUT, timeout=300).returncode
            if code == 0:
                row = load(bus / 'B-public-wpm.done')
                event('PUBLIC_FILE_READY', file=row['file'], empty=row['empty'], timeouts=row['timeouts'])
            else:
                event('PUBLIC_HANDOFF_FAILED', log=str(output.relative_to(ROOT)), returncode=code)
                break
    if now() >= handoff:
        with locked(bus / 'B2A.json'):
            data = load(bus / 'B2A.json')
            if not data['v22_3'].get('checkpoint_handoff_at'):
                data['v22_3']['checkpoint_handoff_at'] = now().isoformat()
                data['v22_3']['next_evaluation'] = 'Saturday paired A152 and public with A eval pool'
                atomic_json(bus / 'B2A.json', data)
                event('SATURDAY_CHECKPOINT_HANDOFF', models=list(data['v22_3'].get('overnight_best', {})))
    time.sleep(10)
event('WATCH_STOPPED', remaining_jobs=[c['job'] for c in load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
                                    if c['job'] in collection.ALLOWED and c['status'] in {'running','claimed'}])
