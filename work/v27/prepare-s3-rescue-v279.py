"""Preregister one alternate-account attempt for each still-missing S3 phase."""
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
root = repo / 'outputs/release/v27-s3'
original, dest = root / 'qualification-preparation-v278', root / 'qualification-rescue-v279'
assert not dest.exists()
queue = load(repo / 'work/v27/queue-diagnosis-v279.json')
assert queue['status'] == 'QUEUED' and queue['first_running_observed_at'] is None
assert queue['inventory']['inventory_gpu_jobs'] == ['v27b-s3-p50-p0-02']
assert (datetime.fromisoformat(queue['time']) - datetime.fromisoformat(queue['submitted_at'])).total_seconds() >= 7200
claims = load(repo / 'outputs/handoff/kaggle-claims.json')['claims']
selection = copy.deepcopy(load(original / 'receipt.json'))
dest.mkdir()
def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')
replacements = []
for mode, shard, account in [('p50', 0, 'acc4'), ('p30', 1, 'acc12'), ('notebook', 0, 'acc4')]:
    old_job = f'v27b-s3-{mode}-p{shard}-02'
    job = f'v27b-s3-{mode}-p{shard}-03'
    claim = next(row for row in claims if row['job'] == old_job)
    assert claim['last_remote_status'] == 'QUEUED' and not claim.get('first_running_observed_at')
    assert not any(row['job'] == job for row in claims)
    old_plan = load(original / (old_job + '.plan.json'))
    old_notebook = load(original / (old_job + '.ipynb'))
    code = ''.join(old_notebook['cells'][0]['source'])
    assignments = {node.targets[0].id: node.value for node in ast.parse(code).body
                   if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    assert ast.literal_eval(assignments['plan']) == old_plan
    payload = json.loads(zlib.decompress(base64.b64decode(
        ast.literal_eval(assignments['payload'].args[0].args[0].args[0]), validate=True)))
    plan = {**old_plan, 'job': job, 'hard_wall_seconds': 10800, 'physical_gpu_hour_cap': 6.0}
    nb = notebook(payload, plan)
    assert ''.join(nb['cells'][0]['source']).replace(repr(plan), repr(old_plan), 1) == code
    write(dest / (job + '.plan.json'), plan)
    write(dest / (job + '.ipynb'), nb)
    item = {'job': job, 'mode': mode, 'shard': shard, 'account': account, 'wall_cap_hours': 3.0,
            'physical_gpu_hour_cap': 6.0, 'plan_sha256': sha(dest / (job + '.plan.json')),
            'notebook_sha256': sha(dest / (job + '.ipynb')), 'replaces': old_job}
    index = next(index for index, row in enumerate(selection['jobs']) if row['job'] == old_job)
    selection['jobs'][index] = item
    replacements.append(item)
selection.update(time=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
                 status='RESCUE_PREPARED_REQUIRE_SEPARATE_CHECK_ACCESS_AND_FRESH_ADMISSION',
                 original_preparation_sha256=sha(original / 'receipt.json'),
                 original_plan_review_sha256=sha(repo / 'outputs/handoff/v22/C/v27C-S3-parity-plans-v278.json'),
                 queue_diagnosis_sha256=sha(repo / 'work/v27/queue-diagnosis-v279.json'),
                 replacements=replacements, original_jobs_preserved=True,
                 selection_policy='Use these preregistered replacement jobs; preserve original late outputs as diagnostics, never choose by their metrics.',
                 launch_deadline='2026-11-16T04:00:00+07:00', GPU_started=False)
write(dest / 'receipt.json', selection)
print(json.dumps({'status': selection['status'], 'jobs': [{k: row[k] for k in ('job', 'account', 'physical_gpu_hour_cap')} for row in replacements]}))
