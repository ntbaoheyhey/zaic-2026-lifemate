"""Prepare I24/I25 continuation only from an actual unchanged passing guard."""
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

repo = Path.cwd()
sys.path[:0] = [str(repo / 'scripts'), str(repo / 'src')]
from v2010_score import prepare_resume
from v2010_g3 import checked_collection
from v2010_dose import pilot_pass

arm = sys.argv[1]
assert arm in {'i24', 'i25'}
parent = repo / 'kaggle/jobs' / f'v20-{arm}-seg01'
collected = repo / 'outputs/kaggle' / parent.name / 'collected'
verdict = repo / 'outputs/handoff/v20' / f'{arm}-seg01-verdict'
load = lambda p: json.loads(Path(p).read_text())
report = load(verdict / 'report.json')
assert report['arm'] == arm.upper() and report['pilot_pass'] is True
assert pilot_pass(report) and report['continuation_eligible'] is True
assert report['guard_status'] == 'CONTINUE' and report['sources_seen'] == 800
assert report['epoch_complete'] is False and report['g1_pass'] is False
checked_collection(collected)
plan = load(parent / 'plan.local.json')
source = repo / 'work' / f'v2010-{arm}-continuation-source'
for name, expected in plan['pins'].items():
    if not name.startswith(('scripts/', 'src/')):
        continue
    content = base64.b64decode(plan['files'][name], validate=True)
    assert hashlib.sha256(content).hexdigest() == expected
    target = source / name
    if target.exists():
        assert target.read_bytes() == content
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
worker = (parent / 'input/fit-worker.py').read_bytes()
assert hashlib.sha256(worker).hexdigest() == load(parent / 'preflight.json')['worker_sha256']
target = source / 'scripts/v20_g0_worker.py'
if target.exists():
    assert target.read_bytes() == worker
else:
    target.write_bytes(worker)
output = repo / 'kaggle/jobs' / f'v20-{arm}-seg02'
assert not output.exists(), 'Reconcile already-prepared continuation; do not regenerate'
prepare_resume(source, parent / 'plan.local.json', verdict, output)
pre = load(output / 'preflight.json')
pre.update(worker_file='fit-worker.py', arm=arm.upper())
(output / 'preflight.json').write_text(json.dumps(pre, indent=2) + '\n')
updated = load(output / 'plan.local.json')
for name, expected in plan['pins'].items():
    if name.startswith(('scripts/', 'src/')):
        assert updated['pins'][name] == expected
assert updated['continuation']['pilot_pass'] is True
assert updated['continuation']['charged_seconds'] == report['charged_seconds']
result = subprocess.run([str(repo / '.venv/bin/python'), str(repo / 'work/v2010-guard/preflight.py'), str(output)], cwd=source, capture_output=True, text=True)
if result.returncode:
    print(result.stderr)
    raise SystemExit(result.returncode)
print(result.stdout)
