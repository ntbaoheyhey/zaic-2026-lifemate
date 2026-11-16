"""Keep public inputs immutable while repairing the outer mount runtime."""
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

repo = Path.cwd()
code = repo / '.worktrees/train'
out = repo / 'work/v2010-public-mount'
sys.path[:0] = [str(code / 'scripts'), str(code / 'src')]
from v208_prepare_public import seal
from v208_public_worker import sha, stage_public_input, validate_plan

load = lambda p: json.loads(Path(p).read_text())
worker = (code / 'scripts/v208_public_worker.py').read_bytes()
reports = []
for index in (0, 1):
    job = repo / 'kaggle/jobs' / f'v20-i22-public-p{index}'
    claim = load(repo / 'outputs/handoff/kaggle-claims.json')['claims']
    assert not any(c['job'] == job.name for c in claim)
    assert not (repo / 'outputs/kaggle' / job.name / 'launch/push-attempt.json').exists()
    old = out / f'original-p{index}'
    runtime_names = ['plan.local.json', 'preflight.json', 'cpu-preflight.json',
                     'input/public-plan.zlib', 'input/public-worker.py', 'kernel/notebook.ipynb']
    if not old.exists():
        for name in runtime_names:
            target = old / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(job / name, target)
    previous = load(old / 'plan.local.json')
    plan = copy.deepcopy(previous)
    manifest = job / 'public-input/manifest.json'
    plan['input_manifest_sha256'] = sha(manifest)
    assert sha(job / 'input/public-input.tar.gz') == previous['input_archive_sha256']
    assert plan['files'] == previous['files'] and plan['pins'] == previous['pins']
    validate_plan(plan)
    runtime = out / f'runtime-p{index}'
    if runtime.exists():
        pre = load(runtime / 'preflight.json')
        assert load(runtime / 'plan.local.json') == plan
        assert (runtime / 'input/public-worker.py').read_bytes() == worker
    else:
        pre = seal(plan, worker, runtime)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        stage = Path(tmp) / 'expanded'
        stage_public_input(job / 'public-input', stage, plan)
        pins = load(manifest)['files_sha256']
        assert sha(stage / 'manifest.json') == plan['input_manifest_sha256']
        assert all(sha(stage / name) == digest for name, digest in pins.items())
        result = subprocess.run([
            sys.executable, '-I', '-S', '-c',
            'import runpy,json,sys;runpy.run_path(sys.argv[1])["validate_plan"](json.loads(open(sys.argv[2]).read()))',
            str(runtime / 'input/public-worker.py'), str(runtime / 'plan.local.json')
        ], capture_output=True, text=True, check=False)
        assert result.returncode == 0, result.stderr
    pre.update(worker_file='public-worker.py', arm='I22-PUBLIC', required_quota_hours=4)
    cpu = load(old / 'cpu-preflight.json')
    cpu.update(plan_sha256=sha(runtime / 'plan.local.json'), expanded_mount_pass=True,
               manifest_sha256=plan['input_manifest_sha256'], file_pins_verified=len(pins))
    for name in ['plan.local.json', 'input/public-plan.zlib', 'input/public-worker.py', 'kernel/notebook.ipynb']:
        shutil.copyfile(runtime / name, job / name)
    (job / 'preflight.json').write_text(json.dumps(pre, indent=2) + '\n')
    (job / 'cpu-preflight.json').write_text(json.dumps(cpu, indent=2) + '\n')
    report = dict(job=job.name, time=datetime.now().astimezone().isoformat(),
                  unchanged_inference_source=True, unchanged_input_archive=True,
                  original_plan_sha256=sha(old / 'plan.local.json'),
                  plan_sha256=sha(job / 'plan.local.json'),
                  worker_sha256=sha(job / 'input/public-worker.py'),
                  manifest_sha256=plan['input_manifest_sha256'],
                  expanded_files_verified=len(pins), no_gpu_push=True)
    (job / 'mount-refresh.json').write_text(json.dumps(report, indent=2) + '\n')
    reports.append(report)
(out / 'cpu-readiness.json').write_text(json.dumps(reports, indent=2) + '\n')
print(json.dumps([{'job': r['job'], 'expanded_files_verified': r['expanded_files_verified'], 'passed': True} for r in reports]))
