import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

repo = Path.cwd()
code = repo / '.worktrees/train'
sys.path[:0] = [str(code / 'scripts'), str(code / 'src')]
from v2010_tail import authorize
from v208_prepare_public import freeze_source

load = lambda p: json.loads(Path(p).read_text())
prepared = repo / 'work/v2010-i18/cpu-prepared-01'
job = repo / 'kaggle/jobs/v20-i18-seg01'
assert not job.exists()
decision = load(repo / 'work/v2010-i18/parallel-decision.json')
assert decision['guard_unchanged'] and decision['pilot_cap_hours'] == 4
guards = {arm: repo / ('outputs/handoff/v20/' + name + '-verdict') for arm, name in [('S2', 's2-seg01'), ('S3', 's3-seg01-r02')]}
authorize(repo, prepared, guards, job, parallel=True)
plan, old = load(job / 'plan.local.json'), load(prepared / 'plan.local.json')
assert set(plan['pins']) == set(old['pins'])
changed = [k for k in plan['pins'] if plan['pins'][k] != old['pins'][k]]
assert set(changed) == {'bundle/config.json', 'scripts/v2010_tail.py'}
assert (job / 'input/fit-worker.py').read_bytes() == (prepared / 'input/fit-worker.py').read_bytes()
config, oldcfg = [json.loads(base64.b64decode(p['files']['bundle/config.json'])) for p in (plan, old)]
assert {k:v for k,v in config.items() if k != 'job'} == {k:v for k,v in oldcfg.items() if k != 'job'}
source = repo / 'work/v2010-i18/parallel-sealed-source'
freeze_source(job / 'plan.local.json', code, source)
worker = source / 'scripts/v20_g0_worker.py'
assert worker.read_bytes() == (job / 'input/fit-worker.py').read_bytes()
subprocess.run([sys.executable, str(repo / 'work/v2010-i18/preflight-launch.py'), str(job), str(source)], check=True)
cpu = load(job / 'cpu-preflight.json')
cpu.update(terminal_guard_authorization_bound=False, actual_first_guards_bound=True, parallel_launch_policy=plan['i18_launch_policy'], preserved_source_files=len([k for k in old['pins'] if k.startswith(('scripts/', 'src/'))]) - 1, training_and_evaluation_inputs_unchanged=True)
(job / 'cpu-preflight.json').write_text(json.dumps(cpu, indent=2) + '\n')
print(json.dumps({'job':job.name, 'changed':changed, 'pins':len(plan['pins']), 'preserved_inputs':True, 'guards':{arm:r['guard_status'] for arm,r in plan['i18_launch_guards'].items()}, 'gpu_hours':0}))
