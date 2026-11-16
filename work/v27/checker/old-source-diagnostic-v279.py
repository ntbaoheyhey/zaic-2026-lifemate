"""Verify retained pre-VK2 raw diagnostics; never qualify a current image."""
import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

repo = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(repo / '.worktrees/ship/scripts'), str(repo / '.worktrees/ship/src')]
from v24_release_parity import read_rows, run_binding, timing

load = lambda path: json.loads(path.read_text())
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('job', choices=['v27b-s3-p30-p0-01', 'v27b-s3-p50-p0-01'])
job = parser.parse_args().job
out = repo / 'outputs/kaggle' / job / 'collected'
launch = out.parent / 'launch'
original = repo / 'outputs/release/v27-s3/qualification-preparation'
review_path = repo / 'outputs/handoff/v22/C/v27C-S3-parity-plans.json'
review = load(review_path)
assert review['verdict'] == 'GO'
assert review['preparation_receipt_sha256'] == sha(original / 'receipt.json')
checked = next(item for item in review['jobs'] if item['job'] == job)
record = load(out / 'collection.json')
assert record['job'] == job and record['notebook_version'] == 1
for name, pin in record['files_sha256'].items():
    path = (out / name).resolve()
    assert path.is_relative_to(out) and sha(path) == pin
assert sha(launch / 'plan.local.json') == checked['plan_sha256'] == record['plan_sha256']
assert sha(launch / 'kernel/notebook.ipynb') == checked['notebook_sha256'] == record['notebook_sha256']
plan = load(launch / 'plan.local.json')
assert plan['source_commit'] == review['source_commit'] == '17eec84a224f483098595f5c8980c68b47afcb65'
target = repo / 'outputs/handoff/v22/C' / ('v27C-' + job + '-diagnostic-only.json')
assert not target.exists(), 'Preserve earlier diagnostic review'
report = {'time': datetime.now().astimezone().isoformat(), 'job': job,
          'verdict': 'NO-GO', 'scope': 'Pre-VK2 diagnostic only; excluded from selected qualification',
          'separate_checker': True, 'collection_sha256': sha(out / 'collection.json'),
          'plan_review_sha256': sha(review_path), 'source_commit': plan['source_commit'],
          'VK2_qualification_eligible': False, 'full_parity_approved': False, 'image_approved': False}
if record['remote_status'] == 'COMPLETE' and load(out / 'wall-result.json')['exit_code'] == 0:
    result = load(out / 'qualification-result.json')
    assert sha(out / 'qualified-release.json') == plan['qualified_release_sha256'] == review['source_release_sha256'] == result['release_sha256']
    assert load(out / 'qualified-release.json') == load(original / 'source/release.json')
    assert result['source_commit'] == plan['source_commit'] and not result['gpu_parity_pass']
    for name in ('mode', 'shard', 'seconds'):
        assert result[name] == plan[name]
    runtime = load(out / 'runtime.json')
    assert runtime['visible_devices'] == 1 and 'T4' in runtime['gpu']
    rows = read_rows(out / 'submission.jsonl', timed=True)
    binding = run_binding(out / 'submission.run.json', rows, plan['qualified_release_sha256'], seconds=plan['seconds'], shard=plan['shard'])
    traces = [json.loads(line) for line in (out / 'submission.traces.jsonl').read_text().splitlines()]
    assert len(rows) == len(traces) == 317 and [row['id'] for row in rows] == [row['id'] for row in traces]
    for row, trace in zip(rows, traces, strict=True):
        assert row['time'] == int(trace['elapsed_seconds'] * 1000)
        assert trace['watchdog_seconds'] == plan['seconds']
    report.update(verdict='DIAGNOSTIC_IDENTITY_VERIFIED', samples=len(rows),
                  prediction_sha256=sha(out / 'submission.jsonl'), latency=timing(rows), runtime_binding=binding)
with target.open('x') as stream:
    json.dump(report, stream, indent=2); stream.write('\n')
print(json.dumps({key: value for key, value in report.items() if key != 'runtime_binding'}))
