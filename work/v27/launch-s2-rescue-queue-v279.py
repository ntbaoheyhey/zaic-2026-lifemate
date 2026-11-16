"""Serialize the two prechecked S2 P50 rescues, preserving every saved push."""
import json
import subprocess
import sys
from pathlib import Path

repo = Path(__file__).resolve().parents[2]
access = json.loads((repo / 'work/v27/s2-rescue-access-v279/complete.json').read_text())
assert access['status'] == 'TWO_ACCOUNTS_EXACT_INPUT_READS_VERIFIED'
jobs = ('v27b-s2pre-p50-p0-02', 'v27b-s2pre-p50-p1-02')
for job in jobs:
    assert not (repo / 'outputs/kaggle' / job / 'launch/push-attempt.json').exists()
    assert not (repo / 'work/v27' / (job + '-launch.log')).exists()
for job in jobs:
    print('START ' + job, flush=True)
    with (repo / 'work/v27' / (job + '-launch.log')).open('x') as stream:
        result = subprocess.run([sys.executable, str(repo / 'work/v27/launch-s2-rescue-v279.py'), job],
            cwd=repo, stdout=stream, stderr=subprocess.STDOUT, check=False)
    print('EXIT ' + job + ' ' + str(result.returncode), flush=True)
    if result.returncode:
        raise SystemExit(result.returncode)
print('Two saved pushes; independent launch verification still required.', flush=True)
