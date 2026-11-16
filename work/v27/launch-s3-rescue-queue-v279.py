"""Serialize three prechecked S3 rescue pushes and stop at the first failure."""
import subprocess
import sys
import json
from pathlib import Path
repo = Path(__file__).resolve().parents[2]
access = json.loads((repo / 'work/v27/s3-rescue-access-v279/complete.json').read_text())
assert access['status'] == 'TWO_ACCOUNTS_EXACT_INPUT_READS_VERIFIED'
assert not (repo / 'outputs/kaggle/v27b-s3-p50-p0-03/launch/push-attempt.json').exists()
for job in ('v27b-s3-p50-p0-03', 'v27b-s3-p30-p1-03', 'v27b-s3-notebook-p0-03'):
    suffix = '-launch.attempt02.log' if job == 'v27b-s3-p50-p0-03' else '-launch.log'
    log = repo / 'work/v27' / (job + suffix)
    assert not log.exists()
    print('START ' + job, flush=True)
    with log.open('x') as stream:
        result = subprocess.run([sys.executable, str(repo / 'work/v27/launch-s3-rescue-v279.py'), job],
                                cwd=repo, stdout=stream, stderr=subprocess.STDOUT, check=False)
    print('EXIT ' + job + ' ' + str(result.returncode), flush=True)
    if result.returncode:
        raise SystemExit(result.returncode)
print('All three pushes recorded; independent launch verification still required.', flush=True)
