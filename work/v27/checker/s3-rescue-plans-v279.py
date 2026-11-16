"""Independently decode S3 rescue plans and preserve the original evidence set."""
import ast
import base64
import hashlib
import json
import zlib
from datetime import datetime
from pathlib import Path

repo = Path(__file__).resolve().parents[3]
load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
root = repo / 'outputs/release/v27-s3'
original, rescue = root / 'qualification-preparation-v278', root / 'qualification-rescue-v279'
bus = repo / 'outputs/handoff/v22'
target = bus / 'C/v27C-S3-rescue-plans-v279.json'
assert not target.exists()
selection = load(rescue / 'receipt.json')
previous = load(bus / 'C/v27C-S3-parity-plans-v278.json')
assert previous['verdict'] == 'GO'
assert selection['original_preparation_sha256'] == previous['preparation_receipt_sha256'] == sha(original / 'receipt.json')
assert selection['original_plan_review_sha256'] == sha(bus / 'C/v27C-S3-parity-plans-v278.json')
queue = load(repo / 'work/v27/queue-diagnosis-v279.json')
assert sha(repo / 'work/v27/queue-diagnosis-v279.json') == selection['queue_diagnosis_sha256']
assert queue['status'] == 'QUEUED' and queue['first_running_observed_at'] is None
assert queue['inventory']['inventory_gpu_jobs'] == ['v27b-s3-p50-p0-02']
assert (datetime.fromisoformat(queue['time']) - datetime.fromisoformat(queue['submitted_at'])).total_seconds() >= 7200
original_receipt = load(original / 'receipt.json')
release = load(original / 'source/release.json')
baseline_path = repo / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
baseline = json.loads(zlib.decompress(baseline_path.read_bytes()))
def decode(path):
    nb = load(path)
    assert len(nb['cells']) == 1 and nb['cells'][0]['outputs'] == []
    code = ''.join(nb['cells'][0]['source'])
    values = {node.targets[0].id: node.value for node in ast.parse(code).body
              if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    payload = json.loads(zlib.decompress(base64.b64decode(
        ast.literal_eval(values['payload'].args[0].args[0].args[0]), validate=True)))
    return code, ast.literal_eval(values['plan']), payload
checked = []
expected_accounts = {('p50', 0): 'acc4', ('p30', 1): 'acc12', ('notebook', 0): 'acc4'}
for item in selection['jobs']:
    job = item['job']
    if 'replaces' not in item:
        assert item in original_receipt['jobs']
        checked.append(next(row for row in previous['jobs'] if row['job'] == job))
        continue
    assert item['account'] == expected_accounts[item['mode'], item['shard']]
    assert item['account'] in load(bus / 'LANES.json')['lanes']['A']['accounts']
    old = item['replaces']
    code, plan, payload = decode(rescue / (job + '.ipynb'))
    prior_code, prior_plan, prior_payload = decode(original / (old + '.ipynb'))
    assert plan == load(rescue / (job + '.plan.json'))
    assert plan == {**prior_plan, 'job': job, 'hard_wall_seconds': 10800, 'physical_gpu_hour_cap': 6.0}
    assert code.replace(repr(plan), repr(prior_plan), 1) == prior_code and payload == prior_payload
    assert payload['release'].encode() == (original / 'source/release.json').read_bytes()
    assert sha(baseline_path) == payload['baseline_plan_sha256']
    for name, pin in release['source_sha256'].items():
        raw = payload['overrides'][name].encode() if name in payload['overrides'] else base64.b64decode(baseline['files'][name.removeprefix('package/')], validate=True)
        assert hashlib.sha256(raw).hexdigest() == sha(original / 'source' / name) == pin
    assert item['plan_sha256'] == sha(rescue / (job + '.plan.json'))
    assert item['notebook_sha256'] == sha(rescue / (job + '.ipynb'))
    checked.append({k: item[k] for k in ('job', 'plan_sha256', 'notebook_sha256')})
assert len(checked) == 5 and len(selection['replacements']) == 3
assert selection['datasets'] == original_receipt['datasets'] and selection['kernels'] == original_receipt['kernels']
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
          'scope': 'Three preregistered alternate-account plans only; exact private input access and fresh physical-quota admission required.',
          'jobs': checked, 'source_commit': release['source_commit'],
          'source_release_sha256': sha(original / 'source/release.json'),
          'preparation_receipt_sha256': sha(rescue / 'receipt.json'),
          'original_preparation_sha256': sha(original / 'receipt.json'),
          'queue_diagnosis_sha256': sha(repo / 'work/v27/queue-diagnosis-v279.json'),
          'decoded_source_files_per_job': len(release['source_sha256']),
          'same_inference': True, 'original_jobs_preserved': True, 'selection_before_results': True,
          'wall_cap_seconds': 10800, 'physical_gpu_hours_per_job': 6.0,
          'separate_checker': True, 'GPU_started': False, 'image_approved': False,
          'script_sha256': sha(Path(__file__))}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'verdict': 'GO', 'replacement_jobs': 3, 'source_files_per_job': len(release['source_sha256']), 'image_approved': False}))
