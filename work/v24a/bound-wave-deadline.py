"""Shorten an unlaunched W2a hard cap to its calendar deadline, preserving the recipe."""

import argparse
import copy
import hashlib
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path[:0] = ['.worktrees/train/scripts', '.worktrees/train/src']
from autopilot_state import locked
from lifemate.run_io import atomic_json
from v22_jobs import seal

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('arm', choices=['F4syn-c', 'F5-c', 'F4-c', 'F5-S50', 'F5syn-c'])
p.add_argument('--deadline', required=True)
p.add_argument('--reserve-minutes', type=int, default=5)
p.add_argument('--duplicates', action='store_true')
a = p.parse_args()
deadline = datetime.fromisoformat(a.deadline)
assert deadline.tzinfo is not None and a.reserve_minutes >= 0
now = datetime.now().astimezone()
bus = Path('outputs/handoff/v22')
manifest_path = bus / ('v251A-W2a-duplicates.json' if a.duplicates else 'v24A-W2a-inputs.json')
load = lambda path: json.loads(Path(path).read_text())
digest = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
with locked(manifest_path):
    manifest = load(manifest_path)
    entry = manifest['arms'][a.arm]
    job = entry['job']
    stage = Path('kaggle/jobs') / job
    launch = Path('outputs/kaggle') / job / 'launch'
    assert not (launch / 'push-attempt.json').exists()
    assert not any(c['job'] == job for c in load('outputs/handoff/kaggle-claims.json')['claims'])
    old = load(stage / 'plan.local.json')
    assert digest(stage / 'plan.local.json') == entry['control_sha256']
    seconds = int((deadline - now - timedelta(minutes=a.reserve_minutes)).total_seconds() // 60) * 60
    seconds = min(seconds, old['hard_wall_seconds'], 32400)
    assert seconds > 0
    if seconds == old['hard_wall_seconds']:
        print(json.dumps({'arm': a.arm, 'unchanged': True, 'cap_seconds': seconds}))
        raise SystemExit(0)
    plan = copy.deepcopy(old)
    plan['hard_wall_seconds'] = seconds
    assert {k: v for k, v in old.items() if k != 'hard_wall_seconds'} == {k: v for k, v in plan.items() if k != 'hard_wall_seconds'}
    root = Path('work/v24a/deadline-caps') / (job + '-' + now.strftime('%H%M%S'))
    root.mkdir(parents=True)
    shutil.copytree(stage, root / 'original')
    output = root / 'bounded'
    output.mkdir()
    report = seal(plan, (stage / 'input/v22-worker.py').read_bytes(), output)
    cpu = load(stage / 'cpu-preflight.json')
    cpu.update(report)
    cpu['deadline_adjustment'] = {'deadline': a.deadline, 'old_cap_seconds': old['hard_wall_seconds'], 'new_cap_seconds': seconds, 'recipe_pins_resume_and_pilot_unchanged': True}
    atomic_json(output / 'cpu-preflight.json', cpu)
    for relative in ['plan.local.json', 'preflight.json', 'cpu-preflight.json', 'input/v22-plan.zlib', 'input/v22-worker.py', 'kernel/notebook.ipynb']:
        (stage / relative).write_bytes((output / relative).read_bytes())
    entry.update(control_sha256=report['plan_sha256'], hard_wall_seconds=seconds, status='LOCAL_PREPARED', calendar_deadline=a.deadline, deadline_adjustment=cpu['deadline_adjustment'])
    atomic_json(manifest_path, manifest)
    atomic_json(root / 'receipt.json', {'time': now.isoformat(), 'job': job, **cpu['deadline_adjustment'], 'old_plan_sha256': digest(root / 'original/plan.local.json'), 'new_plan_sha256': report['plan_sha256'], 'gpu_jobs_launched': 0})
    print(json.dumps({'arm': a.arm, 'cap_hours': seconds / 3600, 'deadline': a.deadline, 'requires_private_input_refresh': True, 'gpu_jobs_launched': 0}))
