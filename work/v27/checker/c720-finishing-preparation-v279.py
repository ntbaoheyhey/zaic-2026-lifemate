"""Review c720 finishing adaptations and prove absent-artifact refusal."""
import ast
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(root / 'work/v27'))
from c720_export_contract_v279 import BASE, BUS, load, sha

work = root / 'work/v27'
target = BUS / 'C/v27C-c720-finishing-preparation-v279.json'
assert not target.exists()
prepared_path = work / 'c720-finishing-prepared-v279.json'
prepared = load(prepared_path)
codes = {}
for row in prepared['scripts']:
    assert sha(work / row['source']) == row['source_sha256']
    assert sha(work / row['target']) == row['target_sha256']
    code = (work / row['target']).read_text()
    compile(code, row['target'], 'exec')
    assert 'v27C-S2-' not in code and 'v27C-S3-' not in code
    assert 'outputs/release/v26-s2-pre' not in code and 'outputs/release/v27-s3' not in code
    codes[row['target']] = code
assert len(codes) == 10
def functions(path, selected):
    tree = ast.parse((work / path).read_text())
    return {n.name: ast.dump(n, include_attributes=False) for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in selected}
assert functions('extract-c720-archive-config-v279.py', {'extract_config'}) == functions('extract-s3-archive-config-v279.py', {'extract_config'})
assert functions('checker/c720-content-v279.py', {'classify', 'fingerprint'}) == functions('checker/s3-content-v279r.py', {'classify', 'fingerprint'})
assert "bound_config(config_path, raw)" in codes['checker/c720-k3-import-v279.py']
assert "verify_loaded_config(image, archive_config)" in codes['checker/c720-k3-import-v279.py']
assert "free>=95" in codes['checker/c720-k3-import-v279.py']
assert "actual_calls_reexecuted" in codes['checker/c720-cpu3-v279.py']
assert "env.call(call['name'],call['arguments']) == event['result']" in codes['checker/c720-cpu3-v279.py']
assert "record['old']" in codes['c720-vm-v279.py'] and "'RESTORED'" in codes['c720-vm-v279.py']
assert "finally:" in codes['c720-smoke-driver-v279.py'] and "'restore'" in codes['c720-smoke-driver-v279.py']
assert "lock.mkdir()" in codes['c720-cpu3-v279.py']
assert "global_lock.mkdir()" in codes['export-c720-v279.py']
assert "'2026-11-16T22:00:00+07:00'" in codes['export-c720-v279.py']
final = codes['checker/c720-final-v279.py']
for item in ("'v27C-c720-scored-reference-v279.json'", "'v27C-c720-context-v279.json'", "'qualification-v279/receipt.json'", "'outputs/public/v27.9-mon/15-g1d-c720.jsonl'", "'v27lb-g1d-c720-public-01'", "'user_reported_score'] == 58.33", "and flags['date_table']", "'final_llm_selected': False", "'K3_checker': 'PASS'", "'K5b_checker': 'PASS'"):
    assert item in final, item
assert "qualification-rescue" not in final and '55.62' not in final and '57.65' not in final
assert "comparison['identical'] == 634" in final and "production['production_evidence_pass']" in final
assert "records['parity']['timeouts_at_50s'] <= 1" in final and "records['parity']['T4_over_27_5s'] <= 70" in final
scripts = [
    ('export-c720-v279.py', []),
    ('checker/c720-tar-scan-v279.py', ['--repo', str(root)]),
    ('extract-c720-archive-config-v279.py', []),
    ('checker/c720-k3-import-v279.py', []),
    ('checker/c720-content-v279.py', []),
    ('checker/c720-final-v279.py', []),
]
assert not (BASE / 'final-build-v279').exists()
lock = root / 'outputs/handoff/mac-model.lockdir/owner.json'
pin = sha(lock) if lock.exists() else None
logs = work / 'checker/c720-finishing-preparation-v279'
logs.mkdir()
refusals = []
for name, flags in scripts:
    result = subprocess.run([sys.executable, str(work / name), *flags, '--execute'], capture_output=True, text=True, timeout=30)
    assert result.returncode == 2 and not result.stderr, (name, result.stdout, result.stderr)
    reply = json.loads(result.stdout)
    assert reply['mutated'] is False
    (logs / (Path(name).stem + '.log')).write_text(result.stdout)
    refusals.append({'script': name, 'missing_artifact_refused': True, 'status': reply['status']})
assert not (BASE / 'final-build-v279').exists()
assert (sha(lock) if lock.exists() else None) == pin
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO', 'separate_checker': True,
    'prepared_receipt_sha256': sha(prepared_path), 'scripts_sha256': {name: sha(work / name) for name in codes},
    'unchanged_archive_config_extractor_and_content_functions': True, 'missing_artifact_refusals': refusals,
    'scope': 'c720 finishing operations preparation only; all real parity/image/archive evidence still required.',
    'active_lock_unchanged': True, 'Docker_called': False, 'image_approved': False, 'C4_approved': False}
with target.open('x') as handle:
    json.dump(report, handle, indent=2)
print(json.dumps({'verdict': 'GO', 'scripts': len(codes), 'refusals': len(refusals), 'scope': report['scope']}))
