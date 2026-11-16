"""Serially launch the four remaining prechecked c720 jobs exactly once."""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[2]
work = root / 'work/v27'
load = lambda p: json.loads(p.read_text())
jobs = [('p50-p1', 'acc12'), ('p30-p0', 'acc6'), ('p30-p1', 'acc19'), ('notebook-p0', 'acc14')]
start = work / 'c720-remaining-launch-started-v279.json'
assert not start.exists()
for _, account in jobs:
    check = load(work / 'c720-dependency-access-v279/checker' / account / 'access-check.json')
    assert check['verdict'] == 'GO' and check['separate_checker'] and check['account'] == account
start.write_text(json.dumps({'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'jobs': jobs}) + '\n')
for mode, account in jobs:
    job = f'v27b-c720-{mode}-01'
    with (work / f'launch-c720-{mode}-v279.log').open('x') as output:
        subprocess.run([sys.executable, str(work / 'launch-c720-parity-v279.py'), job],
            cwd=root, stdout=output, stderr=subprocess.STDOUT, check=True)
    subprocess.run([sys.executable, str(work / 'checker/c720-launch-v279.py'), job], cwd=root, check=True)
    print(json.dumps({'job': job, 'account': account, 'status': 'PUSHED_AND_CHECKED'}), flush=True)
