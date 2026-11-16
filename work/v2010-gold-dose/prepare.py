"""Seal I24 from the exact retained S3 corpus without rebuilding data."""
import base64
import copy
import hashlib
import json
import sys
from pathlib import Path

repo = Path.cwd()
code = repo / '.worktrees/train'
sys.path[:0] = [str(code / 'scripts'), str(code / 'src')]
from v2010_stable import fingerprint, recipe, source_order
from v208_prepare import seal

load = lambda p: json.loads(Path(p).read_text())
sha = lambda b: hashlib.sha256(b).hexdigest()
output = repo / 'kaggle/jobs/v20-i24-seg01'
assert not output.exists(), 'Never repeat a prepared attempt'
parent_path = repo / 'kaggle/jobs/v20-s3-seg01-r02/plan.local.json'
parent = load(parent_path)
files = {k: base64.b64decode(v, validate=True) for k, v in parent['files'].items()}
assert {k: sha(v) for k, v in files.items()} == parent['pins']
control = json.loads(files['bundle/config.json'])
rows = list(map(json.loads, files['bundle/messages.jsonl'].splitlines()))
assert len(rows) == 1282 and control['fit_arm'] == 'S3'
assert sha(files['bundle/messages.jsonl']) == control['messages_sha256']
cfg = dict(control, job=output.name, fit_arm='I24', initiative='I24',
           dose_control_fingerprint=fingerprint(control), learning_rate=5e-5,
           gradient_accumulation=1, attempt_cap_seconds=43200,
           hard_wall_seconds=14400)
assert recipe(cfg, rows)['schedule_total_updates'] == 2564
assert recipe(control, rows)['schedule_total_updates'] == 162
assert not set(cfg['source_ids']) & set(cfg['excluded_ancestry'])
assert all(row['kind'] in ('gold', 'B1', 'B6') and not row.get('function_masked')
           for row in rows)
files['bundle/config.json'] = json.dumps(cfg).encode()
refresh = ['scripts/v2010_stable.py', 'scripts/v2010_dose.py']
for name in refresh:
    files[name] = (code / name).read_bytes()
assert all(files[k] == base64.b64decode(v) for k, v in parent['files'].items()
           if k not in refresh + ['bundle/config.json'])
plan = copy.deepcopy(parent)
assert not plan.get('continuation') and not plan.get('warm_start_spec')
plan.update(job=output.name, hard_wall_seconds=14400, training_seconds=12800,
            files={k: base64.b64encode(v).decode() for k, v in files.items()},
            pins={k: sha(v) for k, v in files.items()})
worker = (repo / 'kaggle/jobs/v20-s3-seg01-r02/input/fit-worker.py').read_bytes()
pre = seal(plan, worker, output)
pre.update(required_quota_hours=12, arm='I24')
(output / 'preflight.json').write_text(json.dumps(pre, indent=2) + '\n')
assert load(output / 'plan.local.json')['pins'] == plan['pins']
source = repo / 'work/v2010-gold-dose/source'
assert not source.exists()
for name, content in files.items():
    if name.startswith(('src/', 'scripts/')):
        p = source / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content)
(source / 'scripts/v20_g0_worker.py').write_bytes(worker)
report = {'prepared': True, 'job': output.name, 'control_job': parent['job'],
          'control_plan_sha256': sha(parent_path.read_bytes()),
          'dose_control_fingerprint': cfg['dose_control_fingerprint'],
          'sources': len(rows), 'source_bytes_identical': True,
          'evaluation_bytes_identical': True, 'inference_bytes_identical': True,
          'source_order_identical': True,
          'first800_ids_sha256': sha(json.dumps([rows[i]['id'] for i in source_order(len(rows), 0)[:800]]).encode()),
          'changed_source_files': refresh, 'pins': len(files),
          'pilot_cap_hours': 4, 'total_cap_hours': 12,
          'gpu_launched': False, 'original_worker_retained': True}
(repo / 'work/v2010-gold-dose/seal-readiness.json').write_text(
    json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
