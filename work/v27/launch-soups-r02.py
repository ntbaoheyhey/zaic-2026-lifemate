"""Launch independently checked soup plans sequentially under live admission."""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
jobs = [('ab', 'acc3', 'v26a-soup-g1a-g1b-public-02'),
        ('ab', 'acc7', 'v26a-soup-g1a-g1b-a152-02'),
        ('ac', 'acc9', 'v26a-soup-g1a-g1c-public-02'),
        ('ac', 'acc8', 'v26a-soup-g1a-g1c-a152-02')]
for pair, account, job in jobs:
    review = json.loads((root / f'outputs/handoff/v22/C/v27C-soup-{pair}-plans-r02.json').read_text())
    assert review['verdict'] == 'GO' and job in (review['public_job'], review['a152_job'])
    launch = root / 'outputs/kaggle' / job / 'launch'
    assert not (launch / 'push-attempt.json').exists(), 'Reconcile, never duplicate: ' + job
    command = [sys.executable, 'work/v27/run-with-read-retry.py', 'scripts/v26a_kaggle.py',
               'push', account, job, '--repo', '.', '--operations-source',
               'outputs/handoff/v22/A/g1/operations-source-v1', '--original-launch',
               'outputs/kaggle/v25a-f4-0163eab2c0-both-01/launch', '--session', 'V27']
    log = root / 'work/v27' / (job + '-push.log')
    assert not log.exists()
    print(json.dumps({'time': datetime.now().astimezone().isoformat(), 'job': job, 'phase': 'live-admission-and-push'}), flush=True)
    with log.open('w') as stream:
        result = subprocess.run(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT)
    print(json.dumps({'time': datetime.now().astimezone().isoformat(), 'job': job, 'returncode': result.returncode, 'log': str(log.relative_to(root))}), flush=True)
    if result.returncode:
        raise SystemExit(result.returncode)
