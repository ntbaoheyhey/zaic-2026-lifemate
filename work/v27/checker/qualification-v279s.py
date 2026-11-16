"""Independently verify exact job/source identity and single-shard raw outputs."""
import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root / '.worktrees/ship/scripts'), str(root / '.worktrees/ship/src')]
from v24_release_parity import read_rows, run_binding, p50_comparison, timing, notebook_execution
from lifemate.run_io import atomic_json
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('job')
job = parser.parse_args().job
assert job.startswith(('v27b-s3-', 'v27b-s2pre-'))
kind = 'S3' if job.startswith('v27b-s3-') else 'S2'
work = root / ('outputs/release/v27-s3' if kind == 'S3' else 'outputs/release/v26-s2-pre') / 'qualification-preparation-v278'
review_path = root / f'outputs/handoff/v22/C/v27C-{kind}-parity-plans-v278.json'
if job == 'v27b-s2pre-notebook-p0-02':
    review_path = root / 'outputs/handoff/v22/C/v27C-S2-notebook-retry-plan-v279.json'
    assert load(review_path)['preparation_receipt_sha256'] == sha(root / 'outputs/release/v26-s2-pre/qualification-retry-v279/receipt.json')
if job in {'v27b-s3-p50-p0-03','v27b-s3-p30-p1-03','v27b-s3-notebook-p0-03'}:
    review_path = root / 'outputs/handoff/v22/C/v27C-S3-rescue-plans-v279.json'
    assert load(review_path)['preparation_receipt_sha256'] == sha(root / 'outputs/release/v27-s3/qualification-rescue-v279/receipt.json')
if job in {'v27b-s2pre-p50-p0-02', 'v27b-s2pre-p50-p1-02'}:
    review_path = root / 'outputs/handoff/v22/C/v27C-S2-rescue-plans-v279.json'
    assert load(review_path)['preparation_receipt_sha256'] == sha(root / 'outputs/release/v26-s2-pre/qualification-rescue-v279/receipt.json')
review = load(review_path)
assert review['verdict'] == 'GO'
checked = next(r for r in review['jobs'] if r['job'] == job)
out = root / 'outputs/kaggle' / job / 'collected'
launch = out.parent / 'launch'
record = load(out / 'collection.json')
for name, pin in record['files_sha256'].items():
    path = (out / name).resolve()
    assert path.is_relative_to(out) and sha(path) == pin
assert sha(launch / 'plan.local.json') == checked['plan_sha256']
assert sha(launch / 'kernel/notebook.ipynb') == checked['notebook_sha256']
assert record['notebook_version'] == 1
target = root / f'outputs/handoff/v22/C/v27C-{job}.json'
assert not target.exists(), 'Preserve the prior checker verdict'
report = {'time': datetime.now().astimezone().isoformat(), 'job': job,
    'collection_sha256': sha(out / 'collection.json'), 'separate_checker': True,
    'producer_metrics_read': False, 'full_parity_approved': False, 'image_approved': False}
if record['remote_status'] != 'COMPLETE' or not (out / 'wall-result.json').exists() or load(out / 'wall-result.json')['exit_code'] != 0:
    report.update(verdict='NO-GO', reason='Terminal run failed; retained logs require diagnosis', remote_status=record['remote_status'])
    atomic_json(target, report)
    print(json.dumps(report))
    raise SystemExit
plan = load(launch / 'plan.local.json')
result = load(out / 'qualification-result.json')
release = load(out / 'qualified-release.json')
assert release == load(work / 'source/release.json')
assert sha(out / 'qualified-release.json') == plan['qualified_release_sha256'] == result['release_sha256']
assert result['status'] == 'COMPLETE_PARITY_REVIEW_PENDING' and not result['gpu_parity_pass']
assert result['source_commit'] == plan['source_commit'] == review['source_commit']
for name in ('mode', 'shard', 'seconds'):
    assert result[name] == plan[name]
runtime = load(out / 'runtime.json')
assert runtime['visible_devices'] == 1 and 'T4' in runtime['gpu']
prediction = out / ('result/jupyter_submission.jsonl' if plan['mode'] == 'notebook' else 'submission.jsonl')
rows = read_rows(prediction, timed=True)
binding = run_binding(prediction.with_suffix('.run.json'), rows, sha(out / 'qualified-release.json'), seconds=plan['seconds'], shard=plan['shard'])
traces = [json.loads(s) for s in prediction.with_suffix('.traces.jsonl').read_text().splitlines()]
assert len(traces) == 317 and [r['id'] for r in rows] == [r['id'] for r in traces]
for row, trace in zip(rows, traces, strict=True):
    assert int(trace['elapsed_seconds'] * 1000) == row['time']
    assert trace['watchdog_seconds'] == plan['seconds']
report.update(verdict='GO', scope='Raw single-shard identity; full634 comparison, validator and ship gates remain.',
    mode=plan['mode'], shard=plan['shard'], samples=len(rows), prediction_sha256=sha(prediction),
    qualified_release_sha256=sha(out / 'qualified-release.json'), source_commit=plan['source_commit'],
    latency=timing(rows), runtime_binding=binding)
if plan['mode'] == 'p50':
    reference = root / ('work/v27/public/v26a-g1d-first-public-01/public.jsonl' if kind == 'S3' else 'outputs/public/v26d-f4-public-recovery-03-public.jsonl')
    assert sha(reference) == release['reference_public_sha256']
    all_rows = read_rows(reference, timed=False)
    assert len(all_rows) == 634
    start = 317 * plan['shard']
    report['p50'] = p50_comparison(all_rows[start:start+317], rows, expected=317)
    report['timeouts_at_50s'] = sum(bool(t.get('watchdog_fired') or t.get('timed_out')) for t in traces)
    report['over_27_5s'] = sum(row['time'] > 27500 for row in rows)
if plan['mode'] == 'notebook':
    report['notebook_execution'] = notebook_execution(work / 'source/predict_notebook.ipynb', out / 'executed-notebook.ipynb', release['source_sha256']['predict_notebook.ipynb'])
atomic_json(target, report)
print(json.dumps({k: v for k, v in report.items() if k not in {'runtime_binding', 'p50'}}))
