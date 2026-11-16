"""Independently decode fixed S2 rescues and recheck preserved selection pins."""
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
root = repo / 'outputs/release/v26-s2-pre'
original, previous, rescue = [root / name for name in (
    'qualification-preparation-v278', 'qualification-retry-v279', 'qualification-rescue-v279')]
bus = repo / 'outputs/handoff/v22'
target = bus / 'C/v27C-S2-rescue-plans-v279.json'
assert not target.exists()
selection = load(rescue / 'receipt.json')
previous_path = bus / 'C/v27C-S2-notebook-retry-plan-v279.json'
review = load(previous_path)
assert review['verdict'] == 'GO' and review['separate_checker']
assert selection['previous_selection_sha256'] == review['preparation_receipt_sha256'] == sha(previous / 'receipt.json')
assert selection['previous_plan_review_sha256'] == sha(previous_path)
assert selection['original_preparation_sha256'] == sha(original / 'receipt.json')
source = load(original / 'source/release.json')
assert sha(original / 'source/release.json') == review['source_release_sha256']
expected_old = {'acc3': 'v27b-s2pre-p50-p0-01', 'acc19': 'v27b-s2pre-p50-p1-01'}
seen = set()
for entry in selection['queue_diagnoses']:
    path = repo / entry['path']
    assert sha(path) == entry['sha256']
    report = load(path)
    assert expected_old[report['account']] == report['job']
    assert report['account'] not in seen
    seen.add(report['account'])
    assert report['status'] == 'QUEUED' and report['first_running_observed_at'] is None
    assert report['inventory']['inventory_gpu_jobs'] == [report['job']]
    assert (datetime.fromisoformat(report['time']) - datetime.fromisoformat(report['submitted_at'])).total_seconds() >= 7200
assert seen == set(expected_old)
baseline_path = repo / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
baseline = json.loads(zlib.decompress(baseline_path.read_bytes()))
def decode(path):
    nb = load(path)
    assert len(nb['cells']) == 1 and nb['cells'][0]['outputs'] == []
    code = ''.join(nb['cells'][0]['source'])
    nodes = {node.targets[0].id: node.value for node in ast.parse(code).body
             if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    payload = json.loads(zlib.decompress(base64.b64decode(
        ast.literal_eval(nodes['payload'].args[0].args[0].args[0]), validate=True)))
    return code, ast.literal_eval(nodes['plan']), payload

checked = []
prior_selection = load(previous / 'receipt.json')
for item in selection['jobs']:
    job = item['job']
    if 'replaces' not in item:
        assert item in prior_selection['jobs']
        checked.append(next(row for row in review['jobs'] if row['job'] == job))
        continue
    assert item['mode'] == 'p50' and item['account'] == {0: 'acc11', 1: 'acc6'}[item['shard']]
    assert item['account'] in load(bus / 'LANES.json')['lanes']['A']['accounts']
    old_job = f"v27b-s2pre-p50-p{item['shard']}-01"
    assert item['replaces'] == old_job and job == old_job[:-2] + '02'
    code, plan, payload = decode(rescue / (job + '.ipynb'))
    prior_code, prior_plan, prior_payload = decode(original / (old_job + '.ipynb'))
    assert plan == load(rescue / (job + '.plan.json')) == {**prior_plan, 'job': job, 'physical_gpu_hour_cap': 6.0}
    assert plan['hard_wall_seconds'] == 10800 and item['wall_cap_hours'] == 3
    assert code.replace(repr(plan), repr(prior_plan), 1) == prior_code and payload == prior_payload
    assert payload['release'].encode() == (original / 'source/release.json').read_bytes()
    assert sha(baseline_path) == payload['baseline_plan_sha256']
    for name, pin in source['source_sha256'].items():
        raw = payload['overrides'][name].encode() if name in payload['overrides'] else base64.b64decode(baseline['files'][name.removeprefix('package/')], validate=True)
        assert hashlib.sha256(raw).hexdigest() == sha(original / 'source' / name) == pin
    assert item['plan_sha256'] == sha(rescue / (job + '.plan.json'))
    assert item['notebook_sha256'] == sha(rescue / (job + '.ipynb'))
    checked.append({key: item[key] for key in ('job', 'plan_sha256', 'notebook_sha256')})
assert len(checked) == 5 and len({row['job'] for row in checked}) == 5
assert len(selection['replacements']) == 2
assert {row['job'] for row in selection['replacements']} == {f'v27b-s2pre-p50-p{n}-02' for n in (0, 1)}
assert selection['datasets'] == prior_selection['datasets'] and selection['kernels'] == prior_selection['kernels']
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
    'scope': 'Two fixed queue-rescue plans; private access and fresh full physical-quota admission remain required.',
    'jobs': checked, 'source_commit': source['source_commit'],
    'source_release_sha256': sha(original / 'source/release.json'),
    'preparation_receipt_sha256': sha(rescue / 'receipt.json'),
    'previous_selection_sha256': sha(previous / 'receipt.json'),
    'previous_plan_review_sha256': sha(previous_path),
    'decoded_source_files_per_job': len(source['source_sha256']),
    'same_inference': True, 'original_jobs_preserved': True, 'selection_before_results': True,
    'wall_cap_seconds': 10800, 'physical_gpu_hours_per_job': 6.0,
    'separate_checker': True, 'GPU_started': False, 'image_approved': False,
    'script_sha256': sha(Path(__file__))}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'verdict': 'GO', 'replacement_jobs': 2, 'source_files_per_job': len(source['source_sha256']), 'image_approved': False}))
