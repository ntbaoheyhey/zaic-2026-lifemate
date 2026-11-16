"""Preserve the terminal notebook failure and prepare one budget-only retry."""
import ast
import base64
import copy
import hashlib
import json
import sys
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(repo / '.worktrees/ship/scripts'), str(repo / '.worktrees/ship/src')]
from v24_release_prepare import notebook

load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
old_job, job = 'v27b-s2pre-notebook-p0-01', 'v27b-s2pre-notebook-p0-02'
root = repo / 'outputs/release/v26-s2-pre'
original = root / 'qualification-preparation-v278'
dest = root / 'qualification-retry-v279'
assert not dest.exists()
raw = repo / 'outputs/kaggle' / old_job / 'collected'
collection = load(raw / 'collection.json')
assert collection['remote_status'] == 'ERROR'
for name, pin in collection['files_sha256'].items():
    assert sha(raw / name) == pin
checker = repo / 'outputs/handoff/v22/C' / ('v27C-' + old_job + '.json')
assert load(checker)['verdict'] == 'NO-GO'
provider_log = next(raw.glob('zaic26-*.log'))
full_log = ''.join(row['data'] for row in load(provider_log))
assert 'subprocess.TimeoutExpired' in full_log and '4901.2319265139995 seconds' in full_log
assert not (raw / 'qualification-result.json').exists()
wall = load(raw / 'wall-result.json')
assert wall['exit_code'] == 1 and wall['hard_wall_seconds'] == 5400
rows = [json.loads(line) for line in (raw / 'result/jupyter_submission.jsonl').read_text().splitlines()]
assert len(rows) == 271
old_plan = load(original / (old_job + '.plan.json'))
nb = load(original / (old_job + '.ipynb'))
assignments = {node.targets[0].id: node.value for node in ast.parse(''.join(nb['cells'][0]['source'])).body
               if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
assert ast.literal_eval(assignments['plan']) == old_plan
encoded = ast.literal_eval(assignments['payload'].args[0].args[0].args[0])
payload = json.loads(zlib.decompress(base64.b64decode(encoded, validate=True)))
plan = {**old_plan, 'job': job, 'hard_wall_seconds': 10800, 'physical_gpu_hour_cap': 6.0}
new_notebook = notebook(payload, plan)
assert ''.join(new_notebook['cells'][0]['source']).replace(repr(plan), repr(old_plan), 1) == ''.join(nb['cells'][0]['source'])
dest.mkdir()
def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')
write(dest / (job + '.plan.json'), plan)
write(dest / (job + '.ipynb'), new_notebook)
diagnosis = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
             'job': old_job, 'cause': 'Registered job wall cap exhausted during ordinary notebook inference',
             'terminal_exception': 'subprocess.TimeoutExpired', 'completed_samples': len(rows),
             'expected_samples': 317, 'wall_elapsed_seconds': wall['elapsed_seconds'],
             'old_wall_cap_seconds': 5400, 'new_wall_cap_seconds': 10800, 'physical_gpu_hour_cap': 6.0,
             'partial_inference_seconds': sum(row['time'] for row in rows) / 1000,
             'collection_sha256': sha(raw / 'collection.json'), 'provider_log_sha256': sha(provider_log),
             'predict_log_sha256': sha(raw / 'predict.log'), 'failure_checker_sha256': sha(checker),
             'source_changed': False, 'watchdog_changed': False, 'retry_count': 1}
write(dest / 'diagnosis.json', diagnosis)
selection = copy.deepcopy(load(original / 'receipt.json'))
selection.update(time=diagnosis['time'], status='RETRY_PREPARED_REQUIRE_SEPARATE_CHECK_AND_FRESH_ADMISSION',
                 original_preparation_sha256=sha(original / 'receipt.json'),
                 original_plan_review='outputs/handoff/v22/C/v27C-S2-parity-plans-v278.json',
                 original_plan_review_sha256=sha(repo / 'outputs/handoff/v22/C/v27C-S2-parity-plans-v278.json'),
                 diagnosis_sha256=sha(dest / 'diagnosis.json'), replaced_job=old_job,
                 retry_job=job, launch_deadline='2026-11-16T04:00:00+07:00')
index = next(index for index, item in enumerate(selection['jobs']) if item['job'] == old_job)
selection['jobs'][index] = {'job': job, 'mode': 'notebook', 'shard': 0, 'account': 'acc14',
                          'wall_cap_hours': 3.0, 'physical_gpu_hour_cap': 6.0,
                          'plan_sha256': sha(dest / (job + '.plan.json')),
                          'notebook_sha256': sha(dest / (job + '.ipynb'))}
write(dest / 'receipt.json', selection)
print(json.dumps({'status': selection['status'], 'job': job, 'completed_prior_rows': len(rows),
                  'cap_seconds': 10800, 'physical_gpu_hours': 6.0, 'GPU_started': False}))
