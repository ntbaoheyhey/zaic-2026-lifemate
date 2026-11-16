"""Verify explicit qualification selections and final-evidence refusal after rescue."""
import ast
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
repo = Path(__file__).resolve().parents[3]
work = repo / 'work/v27'
bus = repo / 'outputs/handoff/v22'
load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
target = bus / 'C/v27C-selected-operations-v279.json'
assert not target.exists()
selections = {}
for kind, folder, prep, review in [
    ('S3', 'v27-s3', 'qualification-rescue-v279', 'v27C-S3-rescue-plans-v279.json'),
    ('S2', 'v26-s2-pre', 'qualification-retry-v279', 'v27C-S2-notebook-retry-plan-v279.json'),
]:
    path = repo / 'outputs/release' / folder / prep / 'receipt.json'
    checked = load(bus / 'C' / review)
    selection = load(path)
    assert checked['verdict'] == 'GO' and checked['separate_checker']
    assert checked['preparation_receipt_sha256'] == sha(path)
    assert {(row['mode'], row['shard']) for row in selection['jobs']} == {('p50', 0), ('p50', 1), ('p30', 0), ('p30', 1), ('notebook', 0)}
    assert len(selection['jobs']) == len(checked['jobs']) == 5
    assert {row['job'] for row in selection['jobs']} == {row['job'] for row in checked['jobs']}
    selections[kind] = {'preparation_sha256': sha(path), 'review_sha256': sha(bus / 'C' / review), 'jobs': [row['job'] for row in selection['jobs']]}
scripts = ['collect-qualification-v279.py', 'checker/qualification-v279r.py',
           'aggregate-qualification-v279r.py', 'checker/s3-final-v279r.py']
for name in scripts:
    ast.parse((work / name).read_text())
context = repo / 'outputs/release/v27-s3/context-v278/release.json'
before = sha(context)
log = work / 'checker/s3-final-v279r-missing-evidence.log'
assert not log.exists()
result = subprocess.run([sys.executable, str(work / 'checker/s3-final-v279r.py'), '--execute'],
                        cwd=repo, capture_output=True, text=True, timeout=30)
with log.open('x') as stream:
    stream.write(result.stdout + result.stderr)
guard = json.loads(result.stdout)
assert result.returncode == 2 and guard['status'] == 'AWAIT_EXACT_S3_C4_EVIDENCE'
assert guard['mutated'] is False and guard['ship_approved'] is False
assert sha(context) == before and not (bus / 'C/v27C-S3-final-v279.json').exists()
old = ast.parse((work / 'checker/s3-final-v279.py').read_text())
new = ast.parse((work / 'checker/s3-final-v279r.py').read_text())
policy = lambda tree: [ast.dump(node) for node in ast.walk(tree) if isinstance(node, ast.Assert) and "flags['recover_empty_search']" in ast.unparse(node)]
assert policy(old) == policy(new) and len(policy(new)) == 1
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
          'scope': 'Explicit selected job sets, compiled operation sources and missing-C4 refusal only; successful final paths remain unexecuted.',
          'selections': selections, 'scripts': {name: sha(work / name) for name in scripts},
          'missing_evidence_guard_exit': 2, 'guard_log_sha256': sha(log),
          'context_unchanged_sha256': before, 'separate_checker': True,
          'source_changed': False, 'image_approved': False, 'ship_approved': False}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'verdict': 'GO', 'selected_jobs_per_kind': 5, 'missing_C4_refused': True, 'ship_approved': False}))
