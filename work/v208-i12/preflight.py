import base64
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ConcretePath = type(Path())
job = Path('kaggle/jobs/v20-i12-rejection-b-01')
pre = json.loads((job / 'preflight.json').read_text())
raw = (job / 'plan.local.json').read_bytes()
plan = json.loads(raw)
sha = lambda b: hashlib.sha256(b).hexdigest()
assert sha(raw) == pre['plan_sha256']
files = {k: base64.b64decode(v) for k, v in plan['files'].items()}
assert all(sha(v) == plan['pins'][k] for k, v in files.items())
config = json.loads(files['bundle/config.json'])
visible = [json.loads(x) for x in files['bundle/evaluation/data/train/train.jsonl'].splitlines()]
assert len(visible) == 100
assert all(set(r) == {'id', 'context', 'history', 'audio_text'} for r in visible)
assert not any('public_test' in name or name.endswith(('messages.jsonl', 'training.jsonl')) for name in files)
for name, data in files.items():
    assert not Path(name).is_absolute() and '..' not in Path(name).parts
    if name.endswith('.py'):
        compile(data, name, 'exec')
    if name.startswith(('scripts/', 'src/')):
        assert data == (Path('.worktrees/train') / name).read_bytes(), name
nb = (job / 'kernel/notebook.ipynb').read_bytes()
assert sha(nb) == pre['notebook_sha256'] and len(nb) < 1_000_000
assert (job/'input/fit-worker.py').read_bytes() == Path('.worktrees/train/scripts/v208_merge_worker.py').read_bytes()
code = ''.join(json.loads(nb)['cells'][0]['source'])
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / 'working').mkdir()
    def mapped(p):
        p = str(p)
        return root / p.removeprefix('/kaggle/') if p.startswith('/kaggle/') else ConcretePath(p)
    calls = []
    class Process:
        def __init__(self, command, **kwargs):
            assert kwargs['start_new_session']
            calls.append(command)
            self.pid = 1
            assert ConcretePath(command[-1]).read_bytes() == raw
        def wait(self, timeout):
            assert 10759 <= timeout <= 10760
            return 0
    with patch('pathlib.Path', mapped), patch('subprocess.Popen', Process):
        exec(compile(code, 'exact-notebook', 'exec'), {})
    assert len(calls) == 1
    assert json.loads((root/'working/wall-result.json').read_text())['hard_budget_seconds'] == 10800
    stage = root / 'stage'
    stage.mkdir()
    for name, data in files.items():
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    command = [sys.executable, '-c', 'import sys,json;from pathlib import Path;sys.path[:0]=' + repr([str(stage/'scripts'), str(stage/'src')]) + ';from v208_rejection import validate_config,trial_seed;root=Path(' + repr(str(stage/'bundle')) + ');cfg=json.loads((root/"config.json").read_text());rows=[json.loads(x) for x in (root/"evaluation/data/train/train.jsonl").read_text().splitlines()];validate_config(cfg,rows);assert len({trial_seed(r["id"],t) for r in rows for t in range(1,5)})==400']
    result = subprocess.run(command, cwd=root, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
report = dict(passed=True, job=job.name, pins=len(files), sources=100, rollouts=400, heldout_overlap=0, fitted_overlap=0, visible_only=True, exact_bootstrap_deadline_seconds=10760, sealed_source_imports=True, training=False, notebook_sha256=pre['notebook_sha256'])
(job/'cpu-preflight.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
