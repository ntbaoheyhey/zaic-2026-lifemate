import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path
from unittest.mock import patch

ConcretePath = type(Path())
job = Path('kaggle/jobs/v20-i13-lr-b-01')
load = lambda p: json.loads(Path(p).read_text())
sha = lambda b: hashlib.sha256(b).hexdigest()
pre = load(job / 'preflight.json')
raw = (job / 'plan.local.json').read_bytes()
plan = json.loads(raw)
assert sha(raw) == pre['plan_sha256']
assert zlib.decompress((job / 'input/fit-plan.zlib').read_bytes()) == raw
files = {k: base64.b64decode(v, validate=True) for k, v in plan['files'].items()}
assert set(files) == set(plan['pins'])
assert all(sha(v) == plan['pins'][k] for k, v in files.items())
config = json.loads(files['bundle/config.json'])
assert config['authorization'] == 'USER PRE-APPROVED v20.6'
assert config['learning_rate'] == 5e-5 and plan['hard_wall_seconds'] == 14400
parent = load('kaggle/jobs/v20-g1-b-02/plan.local.json')
parent_messages = {r['id']: r for r in map(json.loads, base64.b64decode(parent['files']['bundle/messages.jsonl']).splitlines())}
rows = [json.loads(line) for line in files['bundle/messages.jsonl'].splitlines()]
assert len(rows) == 1600 and all(row == parent_messages[row['id']] for row in rows)
assert plan['model'] == parent['model'] and plan['template_sha256'] == parent['template_sha256']
for name, data in files.items():
    assert not Path(name).is_absolute() and '..' not in Path(name).parts
    if name.endswith('.py'):
        compile(data, name, 'exec')
    if name.startswith(('scripts/', 'src/')):
        assert data == Path(name).read_bytes(), name
    if name.endswith('/train.jsonl'):
        visible = [json.loads(line) for line in data.splitlines()]
        assert len(visible) == 50
        assert all(set(row) <= {'id', 'context', 'history', 'audio_text'} for row in visible)
nb = (job / 'kernel/notebook.ipynb').read_bytes()
worker = (job / 'input/fit-worker.py').read_bytes()
assert sha(nb) == pre['notebook_sha256'] and len(nb) < 1_000_000
assert sha(worker) == pre['worker_sha256']
assert worker == Path('scripts/v20_g0_worker.py').read_bytes()
code = ''.join(json.loads(nb)['cells'][0]['source'])
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    (root / 'working').mkdir()
    (root / 'input').mkdir()
    for name in ('fit-plan.zlib', 'fit-worker.py'):
        (root / 'input' / name).write_bytes((job / 'input' / name).read_bytes())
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
            assert ConcretePath(command[1]).read_bytes() == worker
        def wait(self, timeout):
            assert 14359 <= timeout <= 14360
            return 0
    with patch('pathlib.Path', mapped), patch('subprocess.Popen', Process):
        exec(compile(code, 'exact-i13-notebook', 'exec'), {})
    assert len(calls) == 1
    assert load(root / 'working/wall-result.json')['hard_budget_seconds'] == 14400
    stage = root / 'stage'
    stage.mkdir()
    for name, data in files.items():
        p = stage / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    check = '''import sys,json
from pathlib import Path
sys.path[:0]=PATHS
from v20_train_core import fit_recipe
from v208_lr_pilot import evaluate
from v208_cache_probe import MergedCachedProbeSample
from v20_g1_evaluate import runtime_config
root=Path(ROOT)
cfg=json.loads((root/'bundle/config.json').read_text())
rows=[json.loads(line) for line in (root/'bundle/messages.jsonl').read_text().splitlines()]
assert fit_recipe(cfg,rows)['schedule_total_updates']==9801
runtime_config(cfg['controller'])
e=json.loads((root/'bundle/evaluation/config.json').read_text())
assert len(e['panels']['h50'])==50
assert set(e['panels']['h50'])<=set(cfg['excluded_ancestry'])
'''.replace('PATHS', repr([str(stage / 'scripts'), str(stage / 'src')])).replace('ROOT', repr(str(stage)))
    result = subprocess.run([sys.executable, '-c', check], cwd=root, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
report = {'passed': True, 'job': job.name, 'pins': len(files), 'sources': 1600,
          'h50': 50, 'schedule_total_updates': 9801, 'learning_rate': 5e-5,
          'parent_messages_preserved': True, 'heldout_overlap': 0,
          'exact_bootstrap_deadline_seconds': 14360,
          'sealed_source_imports': True, 'notebook_sha256': pre['notebook_sha256']}
(job / 'cpu-preflight.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
