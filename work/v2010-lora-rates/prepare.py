"""Seal I25 from retained I24 bytes, preserving all inference and source inputs."""
import ast
import base64
import copy
import hashlib
import json
import sys
from pathlib import Path

repo = Path.cwd()
code = repo / '.worktrees/train'
sys.path[:0] = [str(code / 'scripts'), str(code / 'src')]
from v2010_stable import fingerprint, recipe
from v208_prepare import seal

load = lambda p: json.loads(Path(p).read_text())
sha = lambda b: hashlib.sha256(b).hexdigest()
output = repo / 'kaggle/jobs/v20-i25-seg01'
assert not output.exists(), 'Never repeat a prepared attempt'
parent_path = repo / 'kaggle/jobs/v20-i24-seg01/plan.local.json'
parent = load(parent_path)
files = {k: base64.b64decode(v, validate=True) for k, v in parent['files'].items()}
assert {k: sha(v) for k, v in files.items()} == parent['pins']
control = json.loads(files['bundle/config.json'])
rows = list(map(json.loads, files['bundle/messages.jsonl'].splitlines()))
assert len(rows) == 1282 and control['fit_arm'] == 'I24'
assert sha(files['bundle/messages.jsonl']) == control['messages_sha256']
cfg = dict(control, job=output.name, fit_arm='I25', initiative='I25',
           rates_control_fingerprint=fingerprint(control), lora_b_to_a_ratio=4)
assert recipe(cfg, rows) == recipe(control, rows)
assert not set(cfg['source_ids']) & set(cfg['excluded_ancestry'])
files['bundle/config.json'] = json.dumps(cfg).encode()
refresh = ['scripts/v20_g0_cuda.py', 'scripts/v2010_stable.py', 'scripts/v2010_rates.py']
for name in refresh:
    files[name] = (code / name).read_bytes()
def definitions(data):
    return {node.name: ast.dump(node, include_attributes=False)
            for node in ast.parse(data).body
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name != 'train'}
current_defs = definitions(files['scripts/v20_g0_cuda.py'])
control_defs = definitions(base64.b64decode(parent['files']['scripts/v20_g0_cuda.py']))
assert current_defs.keys() - control_defs.keys() == {'restore_adapter'}
assert all(current_defs[name] == node for name, node in control_defs.items())
assert all(files[k] == base64.b64decode(v) for k, v in parent['files'].items()
           if k not in refresh + ['bundle/config.json'])
plan = copy.deepcopy(parent)
assert not plan.get('continuation') and not plan.get('warm_start_spec')
plan.update(job=output.name,
            files={k: base64.b64encode(v).decode() for k, v in files.items()},
            pins={k: sha(v) for k, v in files.items()})
worker = (repo / 'kaggle/jobs/v20-i24-seg01/input/fit-worker.py').read_bytes()
pre = seal(plan, worker, output)
pre.update(required_quota_hours=12, arm='I25')
(output / 'preflight.json').write_text(json.dumps(pre, indent=2) + '\n')
source = repo / 'work/v2010-lora-rates/source'
assert not source.exists()
for name, content in files.items():
    if name.startswith(('src/', 'scripts/')):
        p = source / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
(source / 'scripts/v20_g0_worker.py').write_bytes(worker)
report = {'prepared': True, 'job': output.name, 'control_job': parent['job'],
          'control_plan_sha256': sha(parent_path.read_bytes()),
          'rates_control_fingerprint': cfg['rates_control_fingerprint'],
          'sources': len(rows), 'source_bytes_identical': True,
          'evaluation_bytes_identical': True, 'inference_functions_identical': True,
          'training_order_schedule_identical': True, 'changed_source_files': refresh,
          'pins': len(files), 'pilot_cap_hours': 4, 'total_cap_hours_after_pass': 12,
          'learning_rate_B': cfg['learning_rate'], 'learning_rate_A': cfg['learning_rate']/4,
          'gpu_launched': False, 'original_worker_retained': True}
(repo / 'work/v2010-lora-rates/seal-readiness.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
