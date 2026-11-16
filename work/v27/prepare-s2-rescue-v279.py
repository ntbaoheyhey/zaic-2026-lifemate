"""Preregister two fixed S2 P50 queue rescues, preserving checked P30/notebook."""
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
root = repo / 'outputs/release/v26-s2-pre'
original = root / 'qualification-preparation-v278'
previous = root / 'qualification-retry-v279'
dest = root / 'qualification-rescue-v279'
bus = repo / 'outputs/handoff/v22'
assert not dest.exists()
review_path = bus / 'C/v27C-S2-notebook-retry-plan-v279.json'
review = load(review_path)
assert review['verdict'] == 'GO' and review['preparation_receipt_sha256'] == sha(previous / 'receipt.json')
claims = load(repo / 'outputs/handoff/kaggle-claims.json')['claims']
selection = copy.deepcopy(load(previous / 'receipt.json'))
diagnoses = []
for shard, old_account in [(0, 'acc3'), (1, 'acc19')]:
    path = repo / f'work/v27/s2-queue-diagnosis-v279-{old_account}.json'
    diagnosis = load(path)
    old_job = f'v27b-s2pre-p50-p{shard}-01'
    assert diagnosis['job'] == old_job and diagnosis['account'] == old_account
    assert diagnosis['status'] == 'QUEUED' and diagnosis['first_running_observed_at'] is None
    assert diagnosis['inventory']['inventory_gpu_jobs'] == [old_job]
    assert (datetime.fromisoformat(diagnosis['time']) - datetime.fromisoformat(diagnosis['submitted_at'])).total_seconds() >= 7200
    claim = next(row for row in claims if row['job'] == old_job)
    assert claim['last_remote_status'] == 'QUEUED' and not claim.get('first_running_observed_at')
    diagnoses.append({'path': str(path.relative_to(repo)), 'sha256': sha(path)})

dest.mkdir()
def write(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2)
        stream.write('\n')

replacements = []
for shard, account in [(0, 'acc11'), (1, 'acc6')]:
    old_job, job = f'v27b-s2pre-p50-p{shard}-01', f'v27b-s2pre-p50-p{shard}-02'
    assert account in load(bus / 'LANES.json')['lanes']['A']['accounts']
    assert not any(row['job'] == job for row in claims)
    old_plan = load(original / (old_job + '.plan.json'))
    code = ''.join(load(original / (old_job + '.ipynb'))['cells'][0]['source'])
    nodes = {node.targets[0].id: node.value for node in ast.parse(code).body
             if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    assert ast.literal_eval(nodes['plan']) == old_plan and old_plan['hard_wall_seconds'] == 10800
    payload = json.loads(zlib.decompress(base64.b64decode(
        ast.literal_eval(nodes['payload'].args[0].args[0].args[0]), validate=True)))
    plan = {**old_plan, 'job': job, 'physical_gpu_hour_cap': 6.0}
    nb = notebook(payload, plan)
    assert ''.join(nb['cells'][0]['source']).replace(repr(plan), repr(old_plan), 1) == code
    write(dest / (job + '.plan.json'), plan)
    write(dest / (job + '.ipynb'), nb)
    item = {'job': job, 'mode': 'p50', 'shard': shard, 'account': account,
            'wall_cap_hours': 3.0, 'physical_gpu_hour_cap': 6.0, 'replaces': old_job,
            'plan_sha256': sha(dest / (job + '.plan.json')),
            'notebook_sha256': sha(dest / (job + '.ipynb'))}
    index = next(i for i, row in enumerate(selection['jobs']) if row['job'] == old_job)
    selection['jobs'][index] = item
    replacements.append(item)
selection.update(time=datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    status='RESCUE_PREPARED_REQUIRE_SEPARATE_CHECK_ACCESS_AND_FRESH_ADMISSION',
    previous_selection_sha256=sha(previous / 'receipt.json'),
    previous_plan_review_sha256=sha(review_path), queue_diagnoses=diagnoses,
    replacements=replacements, original_jobs_preserved=True,
    selection_policy='Use these two fixed replacements with the prior notebook retry and P30 jobs. Original P50 late outputs are diagnostic only; never choose by metrics.',
    GPU_started=False)
write(dest / 'receipt.json', selection)
print(json.dumps({'status': selection['status'], 'jobs': [
    {key: row[key] for key in ('job', 'account', 'physical_gpu_hour_cap')} for row in replacements]}))
