"""Check the failed raw run and independently decode the budget-only retry."""
import ast
import base64
import hashlib
import json
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
root = repo / 'outputs/release/v26-s2-pre'
original, retry = root / 'qualification-preparation-v278', root / 'qualification-retry-v279'
old_job, job = 'v27b-s2pre-notebook-p0-01', 'v27b-s2pre-notebook-p0-02'
target = repo / 'outputs/handoff/v22/C/v27C-S2-notebook-retry-plan-v279.json'
assert not target.exists()
base = load(original / 'receipt.json')
selection = load(retry / 'receipt.json')
previous_path = repo / selection['original_plan_review']
previous = load(previous_path)
assert selection['original_preparation_sha256'] == sha(original / 'receipt.json') == previous['preparation_receipt_sha256']
assert selection['original_plan_review_sha256'] == sha(previous_path) and previous['verdict'] == 'GO'
raw = repo / 'outputs/kaggle' / old_job / 'collected'
collection = load(raw / 'collection.json')
assert collection['remote_status'] == 'ERROR'
for name, pin in collection['files_sha256'].items():
    assert sha(raw / name) == pin
provider = next(raw.glob('zaic26-*.log'))
log = ''.join(row['data'] for row in load(provider))
assert 'subprocess.TimeoutExpired' in log and '4901.2319265139995 seconds' in log
assert 'Parent appears to have exited' in (raw / 'predict.log').read_text()
assert load(raw / 'wall-result.json')['exit_code'] == 1
prediction = raw / 'result/jupyter_submission.jsonl'
rows = [json.loads(line) for line in prediction.read_text().splitlines()]
traces = [json.loads(line) for line in prediction.with_suffix('.traces.jsonl').read_text().splitlines()]
assert len(rows) == len(traces) == 271
assert all(row['id'] == trace['id'] and int(trace['elapsed_seconds'] * 1000) == row['time']
           and trace['watchdog_seconds'] == 50 for row, trace in zip(rows, traces, strict=True))
assert not (raw / 'qualification-result.json').exists() and not (raw / 'executed-notebook.ipynb').exists()

def decode(path):
    nb = load(path)
    assert len(nb['cells']) == 1 and nb['cells'][0]['outputs'] == []
    code = ''.join(nb['cells'][0]['source'])
    values = {node.targets[0].id: node.value for node in ast.parse(code).body
              if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}
    payload = json.loads(zlib.decompress(base64.b64decode(
        ast.literal_eval(values['payload'].args[0].args[0].args[0]), validate=True)))
    return nb, code, ast.literal_eval(values['plan']), payload

old_nb, old_code, old_plan, old_payload = decode(original / (old_job + '.ipynb'))
nb, code, plan, payload = decode(retry / (job + '.ipynb'))
assert plan == load(retry / (job + '.plan.json'))
assert plan == {**old_plan, 'job': job, 'hard_wall_seconds': 10800, 'physical_gpu_hour_cap': 6.0}
assert payload == old_payload and code.replace(repr(plan), repr(old_plan), 1) == old_code
assert {k: v for k, v in nb.items() if k != 'cells'} == {k: v for k, v in old_nb.items() if k != 'cells'}
release = load(original / 'source/release.json')
assert payload['release'].encode() == (original / 'source/release.json').read_bytes()
assert plan['qualified_release_sha256'] == previous['source_release_sha256'] == sha(original / 'source/release.json')
baseline_path = repo / '.worktrees/ship/kaggle/jobs/v23b-f5-c1646-wpm-all-public-01/input/p0-plan.zlib'
assert sha(baseline_path) == payload['baseline_plan_sha256']
baseline = json.loads(zlib.decompress(baseline_path.read_bytes()))
for name, pin in release['source_sha256'].items():
    raw_source = payload['overrides'][name].encode() if name in payload['overrides'] else base64.b64decode(baseline['files'][name.removeprefix('package/')], validate=True)
    assert hashlib.sha256(raw_source).hexdigest() == sha(original / 'source' / name) == pin
changed = next(item for item in selection['jobs'] if item['job'] == job)
assert changed['account'] == 'acc14' and changed['wall_cap_hours'] == 3 and changed['physical_gpu_hour_cap'] == 6
assert changed['plan_sha256'] == sha(retry / (job + '.plan.json'))
assert changed['notebook_sha256'] == sha(retry / (job + '.ipynb'))
assert [item for item in selection['jobs'] if item['job'] != job] == [item for item in base['jobs'] if item['job'] != old_job]
assert selection['datasets'] == base['datasets'] and selection['kernels'] == base['kernels']
reviewed_jobs = [item for item in previous['jobs'] if item['job'] != old_job]
reviewed_jobs.append({key: changed[key] for key in ('job', 'plan_sha256', 'notebook_sha256')})
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
          'scope': 'One diagnosed notebook retry plan only; fresh full inventory and physical quota reserve required before push.',
          'jobs': reviewed_jobs, 'source_release_sha256': sha(original / 'source/release.json'),
          'source_commit': release['source_commit'], 'controller_commit': release['controller_commit'],
          'preparation_receipt_sha256': sha(retry / 'receipt.json'),
          'original_preparation_sha256': sha(original / 'receipt.json'),
          'raw_collection_sha256': sha(raw / 'collection.json'), 'provider_log_sha256': sha(provider),
          'diagnosis': 'Job wall-cap timeout after271 valid rows; no completed notebook evidence',
          'completed_prior_rows': len(rows), 'source_files_independently_decoded': len(release['source_sha256']),
          'changed_fields': ['job', 'hard_wall_seconds', 'physical_gpu_hour_cap'],
          'wall_cap_seconds': 10800, 'physical_gpu_hour_cap': 6.0, 'minimum_idle_quota_hours': 7.0,
          'same_payload': True, 'same_inference': True, 'separate_checker': True,
          'producer_metrics_read': False, 'GPU_started': False, 'image_approved': False,
          'script_sha256': sha(Path(__file__))}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'verdict': 'GO', 'job': job, 'rows_rederived': len(rows),
                  'decoded_files': len(release['source_sha256']), 'physical_gpu_hours': 6.0, 'image_approved': False}))
