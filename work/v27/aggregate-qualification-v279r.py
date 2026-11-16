"""Assemble full raw qualification, or independently re-derive it for C."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / '.worktrees/ship/scripts'), str(root / '.worktrees/ship/src')]
from v24_release_parity import read_rows, run_binding
from lifemate.run_io import atomic_json
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('kind', choices=['S3', 'S2'])
parser.add_argument('--checker', action='store_true')
args = parser.parse_args()
container = root / ('outputs/release/v27-s3' if args.kind == 'S3' else 'outputs/release/v26-s2-pre')
work = container / 'qualification-preparation-v278'
source = work / 'source'
release = load(source / 'release.json')
reference = root / ('work/v27/public/v26a-g1d-first-public-01/public.jsonl' if args.kind == 'S3' else 'outputs/public/v26d-f4-public-recovery-03-public.jsonl')
assert sha(reference) == release['reference_public_sha256']
preparation_path = work / 'receipt.json'
review_path = root / f'outputs/handoff/v22/C/v27C-{args.kind}-parity-plans-v278.json'
retry = container / 'qualification-retry-v279/receipt.json'
if args.kind == 'S2' and retry.exists():
    assert load(retry)['original_preparation_sha256'] == sha(preparation_path)
    preparation_path = retry
    review_path = root / 'outputs/handoff/v22/C/v27C-S2-notebook-retry-plan-v279.json'
rescue = container / 'qualification-rescue-v279/receipt.json'
if args.kind == 'S3' and rescue.exists():
    assert load(rescue)['original_preparation_sha256'] == sha(work / 'receipt.json')
    preparation_path = rescue
    review_path = root / 'outputs/handoff/v22/C/v27C-S3-rescue-plans-v279.json'
plans_review = load(review_path)
assert plans_review['preparation_receipt_sha256'] == sha(preparation_path)
assert plans_review['verdict'] == 'GO' and plans_review['source_release_sha256'] == sha(source / 'release.json')
parts = {}
for item in load(preparation_path)['jobs']:
    job = item['job']
    out = root / 'outputs/kaggle' / job / 'collected'
    record = load(out / 'collection.json')
    assert record['remote_status'] == 'COMPLETE'
    for name, pin in record['files_sha256'].items():
        assert sha(out / name) == pin
    plan = load(out.parent / 'launch/plan.local.json')
    checked = next(r for r in plans_review['jobs'] if r['job'] == job)
    assert sha(out.parent / 'launch/plan.local.json') == checked['plan_sha256']
    assert sha(out.parent / 'launch/kernel/notebook.ipynb') == checked['notebook_sha256']
    assert sha(out / 'qualified-release.json') == sha(source / 'release.json')
    assert load(out / 'wall-result.json')['exit_code'] == 0
    mode, shard = plan['mode'], plan['shard']
    result = load(out / 'qualification-result.json')
    for key in ('mode', 'shard', 'seconds', 'source_commit'):
        assert result[key] == plan[key]
    pred = out / ('result/jupyter_submission.jsonl' if mode == 'notebook' else 'submission.jsonl')
    rows = read_rows(pred, timed=True)
    run_binding(pred.with_suffix('.run.json'), rows, sha(source / 'release.json'), seconds=plan['seconds'], shard=shard)
    parts[mode, shard] = (pred, out, rows)
assert set(parts) == {('p50', 0), ('p50', 1), ('p30', 0), ('p30', 1), ('notebook', 0)}
evidence = container / ('parity-evidence-v278-checker' if args.checker else 'parity-evidence-v278')
assert not evidence.exists(), 'Preserve every earlier raw parity attempt'
evidence.mkdir()
for mode in ('p50', 'p30'):
    for suffix in ('.jsonl', '.traces.jsonl'):
        (evidence / (mode + suffix)).write_bytes(b''.join(parts[mode, n][0].with_suffix(suffix).read_bytes() for n in (0, 1)))
notebook, notebook_root, _ = parts['notebook', 0]
cli, _, _ = parts['p50', 0]
output = evidence / 'parity.json'
data = Path(os.environ.get('LIFEMATE_DATA_ROOT', str(Path.home() / 'Downloads/train+public_test')))
command = [sys.executable, str(root / '.worktrees/ship/scripts/v24_release_parity.py'),
    '--reference', str(reference), '--p50', str(evidence / 'p50.jsonl'), '--p30', str(evidence / 'p30.jsonl'),
    '--p30-traces', str(evidence / 'p30.traces.jsonl'), '--output', str(output),
    '--source-commit', release['source_commit'], '--notebook', str(notebook), '--notebook-cli', str(cli),
    '--qualified-release', str(source / 'release.json'),
    '--p50-runs', *[str(parts['p50', n][0].with_suffix('.run.json')) for n in (0, 1)],
    '--p30-runs', *[str(parts['p30', n][0].with_suffix('.run.json')) for n in (0, 1)],
    '--notebook-run', str(notebook.with_suffix('.run.json')), '--notebook-cli-run', str(cli.with_suffix('.run.json')),
    '--notebook-source', str(source / 'predict_notebook.ipynb'),
    '--executed-notebook', str(notebook_root / 'executed-notebook.ipynb'), '--data-root', str(data)]
subprocess.run(command, cwd=root, check=True)
report = load(output)
p50 = read_rows(evidence / 'p50.jsonl', timed=True)
traces = [json.loads(s) for s in (evidence / 'p50.traces.jsonl').read_text().splitlines()]
assert len(traces) == 634 and [r['id'] for r in p50] == [t['id'] for t in traces]
timeouts = sum(bool(t.get('watchdog_fired') or t.get('timed_out')) for t in traces)
slow = sum(r['time'] > 27500 for r in p50)
summary = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO' if report['status'] == 'PASS' else 'NO-GO',
    'scope': 'Full raw GPU parity/validator only; image K1-K5/K5b, CPU smoke and tar C4 still required.',
    'preparation_receipt': str(preparation_path.relative_to(root)), 'preparation_receipt_sha256': sha(preparation_path),
    'plan_review': str(review_path.relative_to(root)), 'plan_review_sha256': sha(review_path),
    'kind': args.kind, 'source_commit': release['source_commit'], 'qualified_release_sha256': sha(source / 'release.json'),
    'parity_report': str(output.relative_to(root)), 'parity_sha256': sha(output),
    'p50_identical': report['p50']['identical'], 'p30_unexpected': len(report['p30']['unexpected']),
    'notebook_identical': report['notebook']['predictions_identical'], 'timeouts_at_50s': timeouts,
    'T4_over_27_5s': slow, 'timing_ship_gate_pass': timeouts <= 1 and slow <= 70,
    'producer_metrics_read': False, 'separate_checker': args.checker,
    'image_approved': False, 'public_score': None}
target = root / f'outputs/handoff/v22/C/v27C-{args.kind}-full-parity-v278.json' if args.checker else evidence / 'summary.json'
assert not target.exists()
atomic_json(target, summary)
print(json.dumps(summary))
