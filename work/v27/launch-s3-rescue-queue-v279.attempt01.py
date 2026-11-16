"""Serialize three prechecked S3 rescue pushes and stop at the first failure."""
import subprocess
import sys
from pathlib import Path
repo = Path(__file__).resolve().parents[2]
for job in ('v27b-s3-p50-p0-03', 'v27b-s3-p30-p1-03', 'v27b-s3-notebook-p0-03'):
    log = repo / 'work/v27' / (job + '-launch.log')
    assert not log.exists()
    print('START ' + job, flush=True)
    with log.open('x') as stream:
        result = subprocess.run([sys.executable, str(repo / 'work/v27/launch-s3-rescue-v279.py'), job],
                                cwd=repo, stdout=stream, stderr=subprocess.STDOUT, check=False)
    print('EXIT ' + job + ' ' + str(result.returncode), flush=True)
    if result.returncode:
        raise SystemExit(result.returncode)
print('All three pushes recorded; independent launch verification still required.', flush=True)
