"""Prepare one measured S3 epoch evaluation; no launch or model inference."""
import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zlib

repo = Path.cwd()
sys.path[:0] = [str(repo / 'scripts'), str(repo / 'src')]
from v2010_epoch import prepare
from v2010_epoch_reuse import selected_gold_ids
from v208_g1_eval_worker import evaluation_modes

load = lambda path: json.loads(Path(path).read_text())
sha = lambda data: hashlib.sha256(data).hexdigest()
parent = repo / 'kaggle/jobs/v20-s3-seg02/plan.local.json'
collected = repo / 'outputs/kaggle/v20-s3-seg02/collected'
guard = repo / 'outputs/handoff/v20/s3-seg02-verdict'
bundle = repo / 'outputs/handoff/v20/g1-evaluation-input-02'
output = repo / 'kaggle/jobs/v20-s3-epoch01-eval-01'

assert not output.exists(), 'Reuse an existing preparation; never rebuild it'
boundary = load(guard / 'report.json')
assert boundary['arm'] == 'S3' and boundary['epoch'] == 1
assert boundary['guard_status'] == 'CONTINUE' and boundary['epoch_complete']
assert boundary['sources_seen'] == 1282
assert boundary['charged_seconds'] < 28800
pre = prepare(repo, parent, collected, guard, output,
              evaluation_bundle=bundle, reuse_guard=True)
raw = (output / 'plan.local.json').read_bytes()
plan = json.loads(raw)
files = {name: base64.b64decode(value, validate=True)
         for name, value in plan['files'].items()}
assert {name: sha(data) for name, data in files.items()} == plan['pins']
assert zlib.decompress((output / 'input/eval-plan.zlib').read_bytes()) == raw
assert sha(raw) == pre['plan_sha256']
assert plan['training'] is False and plan['epoch_guard_reuse'] is True
assert plan['panels'] == {'H150': 130, 'A152': 152}
assert not plan['evaluation_labels_uploaded'] and not plan['final_states_uploaded']
assert pre['hard_wall_seconds'] <= boundary['remaining_seconds']
spec = json.loads(files['spec.json'])
ids = load(bundle / 'manifest.json')['panels']['H150']
fresh = selected_gold_ids(spec, ids)
assert len(fresh) == 130
assert evaluation_modes(plan, spec) == (('gold', 'H150'), ('audio', 'A152'))
parent_plan = load(parent)
changed = [name for name in parent_plan['files']
           if name.startswith(('src/', 'scripts/')) and name in files
           and files[name] != base64.b64decode(parent_plan['files'][name])]
assert changed == ['scripts/v20_g1_evaluate.py'], changed
assert not any(name.endswith(('messages.jsonl', 'h20.jsonl'))
               or 'public_test' in name for name in files)
for name, data in files.items():
    assert not Path(name).is_absolute() and '..' not in Path(name).parts
    if name.endswith('.py'):
        compile(data, name, 'exec')
    if name.endswith('/train.jsonl') or name in ('g1-evaluation/gold.jsonl', 'g1-evaluation/audio.jsonl'):
        assert all(set(json.loads(line)) <= {'id', 'context', 'history', 'audio_text', 'audio_path', 'audio'}
                   for line in data.splitlines())
assert sha((output / 'input/eval-worker.py').read_bytes()) == pre['worker_sha256']
assert sha((output / 'kernel/notebook.ipynb').read_bytes()) == pre['notebook_sha256']
with tempfile.TemporaryDirectory() as temp:
    stage = Path(temp)
    for name, data in files.items():
        if name.startswith(('src/', 'scripts/')):
            path = stage / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
    env = dict(os.environ, PYTHONPATH=str(stage / 'scripts') + os.pathsep + str(stage / 'src'))
    result = subprocess.run([sys.executable, '-c',
        'from v20_g1_evaluate import G1GoldSample, G1AudioSample; '
        'from v2010_epoch_reuse import selected_gold_ids'],
        cwd=stage, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
report = {'passed': True, 'job': output.name, 'pins': len(files),
          'actual_guard_bound': True, 'sources_seen': boundary['sources_seen'],
          'retained_gold': 20, 'fresh_gold': 130, 'audio': 152,
          'isolated_imports': True, 'cumulative_arm_cap_seconds': 28800,
          'evaluation_cap_seconds': pre['hard_wall_seconds'],
          'source_changes_from_parent': changed,
          'training_or_inference_repeated': False, 'gpu_launched': False}
(output / 'cpu-preflight.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
