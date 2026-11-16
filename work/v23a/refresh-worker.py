"""Re-seal only an unstarted arm's tested supervisor, preserving its training state."""
import argparse
import base64
import copy
import datetime
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, 'scripts')
from v22_jobs import digest, seal
from v22_assets import expand_assets, externalize

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--manifest', required=True)
p.add_argument('--arm', action='append', required=True)
a = p.parse_args()
bus = Path('outputs/handoff/v22')
path = bus / a.manifest
load = lambda p: json.loads(Path(p).read_text())
manifest = load(path)
worker = Path('scripts/v22_worker.py').read_bytes()
sources = {name: Path('scripts', name).read_bytes() for name in ('v22_worker.py', 'v22_resume.py')}
checks = load(bus / 'A7-v23-checks.json')
assert checks['passed'] and all(checks['source_sha256'][name] == digest(value) for name, value in sources.items())
claims = load('outputs/handoff/kaggle-claims.json')['claims']
key = 'scripts/v22_worker.py'
for arm in a.arm:
    record = manifest['arms'][arm]
    job = Path('kaggle/jobs') / record['job']
    assert not any(c['job'] == job.name for c in claims)
    assert not (Path('outputs/kaggle') / job.name / 'launch/push-attempt.json').exists()
    plan = load(job / 'plan.local.json')
    assert digest((job / 'plan.local.json').read_bytes()) == record['control_sha256']
    assert plan['config']['arm_name'] == arm
    if all(plan['pins']['scripts/' + name] == digest(value) for name, value in sources.items()):
        print(json.dumps({'arm': arm, 'status': 'already_current'}))
        continue
    shared = Path(record.get('asr_shared_assets', manifest.get('shared_assets', 'work/v22/wpm-eval/shared-assets')))
    plan = expand_assets(plan, shared)
    before = copy.deepcopy(plan)
    previous = load(job / 'cpu-preflight.json')
    for name, value in sources.items():
        plan['files']['scripts/' + name] = base64.b64encode(value).decode()
        plan['pins']['scripts/' + name] = digest(value)
    restored = copy.deepcopy(plan)
    for name in sources:
        restored['files']['scripts/' + name] = before['files']['scripts/' + name]
        restored['pins']['scripts/' + name] = before['pins']['scripts/' + name]
    assert restored == before, 'Only supervisor and resume-loader bytes and pins may change'
    plan = externalize(plan, shared)
    temporary = Path(tempfile.mkdtemp(prefix=job.name + '-', dir='work/v23a'))
    try:
        ready = seal(plan, worker, temporary)
        extra = {k: v for k, v in previous.items() if k not in ready}
        extra.update(worker_refresh={'prior_sha256': before['pins'][key], 'sha256': digest(worker), 'only_supervisor_changed': True})
        extra['worker_refresh']['only_supervisor_changed'] = False
        extra['worker_refresh']['only_supervisor_and_resume_loader_changed'] = True
        extra['worker_refresh']['resume_loader_sha256'] = digest(sources['v22_resume.py'])
        (temporary / 'cpu-preflight.json').write_text(json.dumps({**ready, **extra}, indent=2) + '\n')
        for name in ['input/v22-plan.zlib', 'input/v22-worker.py', 'kernel/notebook.ipynb', 'plan.local.json', 'preflight.json', 'cpu-preflight.json']:
            os.replace(temporary / name, job / name)
    finally:
        shutil.rmtree(temporary)
    record['control_sha256'] = ready['plan_sha256']
    record['status'] = 'LOCAL_FRIDAY_PREPARED' if a.manifest == 'A7-friday-inputs.json' else 'LOCAL_PREPARED'
    record['worker_refresh'] = extra['worker_refresh']
    record['worker_refreshed_at'] = datetime.datetime.now().astimezone().isoformat()
    temp_manifest = path.with_suffix('.tmp')
    temp_manifest.write_text(json.dumps(manifest, indent=2) + '\n')
    temp_manifest.replace(path)
    print(json.dumps({'arm': arm, 'status': 'supervisor_refreshed', 'training_state_unchanged': True}), flush=True)
