"""Check exact c720 completion routes and refusal before any terminal collection."""
import ast
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
work = root / 'work/v27'
bus = root / 'outputs/handoff/v22'
base = root / 'outputs/release/v27-g1d-c720'
load = lambda p: json.loads(p.read_text())
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
target = bus / 'C/v27C-c720-completion-preparation-v279.json'
assert not target.exists()
tools = load(work / 'c720-completion-tools-v279.json')
for name, pin in {**tools['source_files_sha256'], **tools['output_files_sha256']}.items():
    assert sha(work / name) == pin
plans = load(base / 'qualification-v279/receipt.json')
review = load(bus / 'C/v27C-c720-parity-plans-v279.json')
assert review['verdict'] == 'GO' and review['preparation_receipt_sha256'] == sha(base / 'qualification-v279/receipt.json')
jobs = {row['job'] for row in plans['jobs']}
assert len(jobs) == 5
for item in plans['jobs']:
    launch = root / 'outputs/kaggle' / item['job'] / 'launch'
    checked = load(bus / f'C/v27C-{item["job"]}-launch-v279.json')
    assert checked['verdict'] == 'GO' and checked['account'] == item['account']
    for name, pin in checked['evidence'].items():
        assert sha(launch / name) == pin
    assert sha(launch / 'plan.local.json') == item['plan_sha256']
    assert sha(launch / 'kernel/notebook.ipynb') == item['notebook_sha256']
collector = (work / 'collect-c720-v279.py').read_text()
raw = (work / 'checker/c720-qualification-v279.py').read_text()
aggregate = (work / 'aggregate-c720-v279.py').read_text()
for code in (collector, raw, aggregate):
    tree = ast.parse(code)
    selections = [ast.literal_eval(n) for n in ast.walk(tree) if isinstance(n, ast.Set)
                  and len(n.elts) == 5 and all(isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.startswith('v27b-c720-') for x in n.elts)]
    assert selections == [jobs]
    assert 'v27b-s3-' not in code and 'v26a-g1d-first-public-01' not in code
    assert 'kernels_push' not in code and 'cancel_kernel' not in code
assert "claim['session'] == 'V27' and claim['notebook_version'] == 1" in collector
assert "api.kernels_output(claim['kernel_slug'] + '/1'" in collector
assert "assert not out.exists()" in collector and "force=False" in collector
assert collector.index("assert not out.exists()") < collector.index("api = authenticate(")
assert "edit_claims(" in collector and "models/" not in collector
assert 'v24_release_parity import' in raw and 'run_binding(' in raw and 'notebook_execution(' in raw
assert "release == load(work / 'source/release.json')" in raw
assert "read_rows(reference, timed=False)" in raw
for option in ('--p50-runs', '--p30-runs', '--notebook-run', '--executed-notebook', '--data-root'):
    assert option in aggregate
assert "report['status'] == 'PASS' and timeouts <= 1 and slow <= 70" in aggregate
assert "raw_check['verdict'] == 'GO'" in aggregate
assert "'producer_metrics_read': False" in aggregate
assert "'parity-evidence-v279-checker' if args.checker" in aggregate
reference = root / 'outputs/public/v27.9-mon/15-g1d-c720.jsonl'
assert sha(reference) == load(base / 'qualification-v279/source/release.json')['reference_public_sha256']
assert sha(reference) == '599446b34353a7a5a9941e9ddd232b9e497baad6d548b01a33637f4c50c6718a'
out = work / 'checker/c720-completion-preparation-v279'
out.mkdir()
checks = []
for name in tools['output_files_sha256']:
    result = subprocess.run([sys.executable, str(work / name), '--help'], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    checks.append({'script': name, 'help_import': 'PASS'})
for name in ('collect-c720-v279.py', 'checker/c720-qualification-v279.py'):
    result = subprocess.run([sys.executable, str(work / name), 'v27b-s3-p50-p0-03'], capture_output=True, text=True)
    assert result.returncode != 0 and 'AssertionError' in result.stderr
    (out / (Path(name).stem + '-wrong-job.log')).write_text(result.stdout + result.stderr)
    checks.append({'script': name, 'wrong_candidate_rejected': True})
assert not (base / 'parity-evidence-v279').exists() and not (base / 'parity-evidence-v279-checker').exists()
assert not any((root / 'outputs/kaggle' / job / 'collected').exists() for job in jobs)
for flags in ([], ['--checker']):
    result = subprocess.run([sys.executable, str(work / 'aggregate-c720-v279.py'), *flags], capture_output=True, text=True)
    assert result.returncode != 0 and 'collection.json' in result.stderr
    (out / ('aggregate-checker-missing.log' if flags else 'aggregate-missing.log')).write_text(result.stdout + result.stderr)
assert not (base / 'parity-evidence-v279').exists() and not (base / 'parity-evidence-v279-checker').exists()
assert not any((root / 'outputs/kaggle' / job / 'collected').exists() for job in jobs)
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
    'separate_checker': True, 'scripts_sha256': tools['output_files_sha256'],
    'fixed_jobs': sorted(jobs), 'checks': checks, 'missing_collections_refused_before_mutation': True,
    'reference_sha256': sha(reference), 'plan_review_sha256': sha(bus / 'C/v27C-c720-parity-plans-v279.json'),
    'scope': 'Prepared terminal collection and raw/full parity routes only; no runtime result, parity or image approval.',
    'parity_approved': False, 'image_approved': False}
target.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
