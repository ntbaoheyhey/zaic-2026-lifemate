"""Bounded collection of this chat's existing screen jobs; never launch GPU work."""
import datetime
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path[:0] = ['.worktrees/ship/scripts', '.worktrees/ship/src']
from v22_asr_screen_report import measure_collection, report
from lifemate.run_io import atomic_json

jobs = ['v22b-asr-whisper-small-01', 'v22b-asr-whisper-large-02', 'v22b-asr-qx-03']
bus = Path('outputs/handoff/v22')
end = time.monotonic() + 3 * 3600
while time.monotonic() < end:
    claims = json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims']
    changed = False
    for job in jobs:
        claim = next(row for row in claims if row['job'] == job)
        if claim['status'] not in {'running', 'claimed'}:
            continue
        now = datetime.datetime.now().astimezone()
        due = datetime.datetime.fromisoformat(claim['next_status_after'])
        if now < due:
            continue
        snapshot = subprocess.run([sys.executable, '-u', 'work/v22b/monitor.py', '--job', job, '--logs'], text=True, capture_output=True, timeout=55)
        print(snapshot.stdout, end='', flush=True)
        if snapshot.returncode:
            print('MONITOR_ERROR', job, snapshot.stderr[-500:], flush=True)
            continue
        fresh = next(row for row in json.loads(Path('outputs/handoff/kaggle-claims.json').read_text())['claims'] if row['job'] == job)
        if fresh.get('last_remote_status') not in {'COMPLETE', 'ERROR'}:
            continue
        state = (bus / 'B-NOW.md').read_text().splitlines()
        state[2] = 'Next: collecting terminal ' + job + '; keep tensors on Kaggle, score complete held-out epochs locally.'
        state[-1] = 'Updated: ' + now.isoformat()
        (bus / 'B-NOW.md').write_text('\n'.join(state) + '\n')
        collected = subprocess.run([sys.executable, '-u', 'work/v22b/collect-asr.py', job], text=True, capture_output=True, timeout=240)
        print(collected.stdout, end='', flush=True)
        if collected.returncode:
            raise RuntimeError('Collection requires inspection: ' + job + ' ' + collected.stderr[-1000:])
        changed = True
    if changed:
        rows, retained, collections = [], [], []
        for job in jobs:
            directory = Path('outputs/kaggle') / job / 'collected'
            if not (directory / 'collection.json').exists():
                continue
            epochs, checkpoints = measure_collection(Path.home()/'Downloads/train+public_test', bus/'asr-data', directory)
            rows.extend(epochs)
            retained.extend(checkpoints)
            collections.append(job)
        markdown, selection = report(rows, retained)
        (bus / 'asr-screen-collected.md').write_text(markdown)
        atomic_json(bus/'asr-screen-collected.json', {'epochs':rows, 'retained':retained, 'collections':collections, **selection})
        print(json.dumps({'collected_jobs':collections,'epochs':len(rows),'selected':selection['selected'],'second':selection['second']}),flush=True)
        if len(collections) == len(jobs):
            print('ALL_B2_SCREEN_JOBS_COLLECTED', flush=True)
            break
    subprocess.run([sys.executable, 'work/v22b/record-live-metrics.py'], check=True, stdout=subprocess.DEVNULL)
    time.sleep(30)
else:
    raise TimeoutError('Screen collection window ended; inspect live state')
