"""Launch the exact separately checked retained middle evaluation pair."""
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
review = json.loads((root / 'outputs/handoff/v22/C/v27C-g1d-c1440-plans.json').read_text())
assert review['verdict'] == 'GO'
for panel, account in [('public', 'acc14'), ('a152', 'acc6')]:
    job = review[panel + '_job']
    launch = root / 'outputs/kaggle' / job / 'launch'
    assert hashlib.sha256((launch / 'plan.local.json').read_bytes()).hexdigest() == review[panel + '_plan_sha256']
    assert not (launch / 'push-attempt.json').exists()
    log = root / 'work/v27' / (job + '-push.log')
    assert not log.exists()
    command = [sys.executable, 'work/v27/run-with-read-retry.py', 'scripts/v26a_kaggle.py',
        'push', account, job, '--repo', '.', '--operations-source',
        'outputs/handoff/v22/A/g1/operations-source-v1', '--original-launch',
        'outputs/kaggle/v25a-f4-0163eab2c0-both-01/launch', '--session', 'V27']
    with log.open('w') as stream:
        result = subprocess.run(command, cwd=root, stdout=stream, stderr=subprocess.STDOUT)
    print(json.dumps({'time': datetime.now().astimezone().isoformat(), 'job': job,
                      'returncode': result.returncode, 'log': str(log.relative_to(root))}), flush=True)
    if result.returncode:
        raise SystemExit(result.returncode)
