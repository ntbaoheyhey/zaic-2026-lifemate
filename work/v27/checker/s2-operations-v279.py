"""Check actual selected routing and missing-parity refusal without provider/Docker actions."""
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
target = bus / 'C/v27C-S2-operations-v279.json'
assert not target.exists()
sys.dont_write_bytecode = True
scripts = ['seal-s2-v279.py', 'checker/s2-seal-v279.py', 'build-s2-final-v279.py',
           'run-k5-s2-final-v279.py', 'checker/qualification-v279s.py',
           'aggregate-qualification-v279s.py', 'launch-s2-rescue-v279.py',
           's2-rescue-access-v279.py', 'checker/s2-rescue-launches-v279.py']
for name in scripts:
    ast.parse((work / name).read_text())

def prefix(path, stop_name, argv):
    statements = []
    for node in ast.parse(path.read_text()).body:
        statements.append(node)
        if isinstance(node, ast.Assign) and any(isinstance(item, ast.Name) and item.id == stop_name for item in node.targets):
            break
    else:
        raise AssertionError('Missing inspected stop boundary')
    saved = sys.argv
    namespace = {'__file__': str(path), '__name__': '__main__'}
    try:
        sys.argv = [str(path), *argv]
        exec(compile(ast.Module(body=statements, type_ignores=[]), str(path), 'exec'), namespace)
    finally:
        sys.argv = saved
    return namespace

selections = {}
for kind, directory in [('S3', 'v27-s3'), ('S2', 'v26-s2-pre')]:
    selection_path = repo / 'outputs/release' / directory / 'qualification-rescue-v279/receipt.json'
    selection = load(selection_path)
    review_path = bus / f'C/v27C-{kind}-rescue-plans-v279.json'
    review = load(review_path)
    assert review['verdict'] == 'GO' and review['separate_checker']
    assert review['preparation_receipt_sha256'] == sha(selection_path)
    assert {(item['mode'], item['shard']) for item in selection['jobs']} == {('p50', 0), ('p50', 1), ('p30', 0), ('p30', 1), ('notebook', 0)}
    assert len(selection['jobs']) == 5
    for item in selection['jobs']:
        namespace = prefix(work / 'checker/qualification-v279s.py', 'checked', [item['job']])
        assert namespace['checked']['plan_sha256'] == item['plan_sha256']
        assert namespace['checked']['notebook_sha256'] == item['notebook_sha256']
        assert namespace['review']['verdict'] == 'GO'
    namespace = prefix(work / 'aggregate-qualification-v279s.py', 'plans_review', [kind])
    assert namespace['preparation_path'] == selection_path and namespace['review_path'] == review_path
    selections[kind] = {'selection_sha256': sha(selection_path), 'review_sha256': sha(review_path),
        'jobs': [item['job'] for item in selection['jobs']]}

context_paths = [repo / 'outputs/release/v27-s3/context-v278/release.json',
                 repo / 'outputs/release/v26-s2-pre/context-v279/release.json']
before = {str(path.relative_to(repo)): sha(path) for path in context_paths}
assert all(load(path)['status'] == 'qualification' for path in context_paths)
context_review = load(bus / 'C/v27C-S2-context-v279.json')
assert before[str(context_paths[1].relative_to(repo))] == context_review['release_sha256']
log = work / 'checker/s2-seal-v279-missing-parity.log'
assert not log.exists()
result = subprocess.run([sys.executable, str(work / 'seal-s2-v279.py'), '--execute'],
    cwd=repo, capture_output=True, text=True, timeout=30)
with log.open('x') as stream:
    stream.write(result.stdout + result.stderr)
guard = json.loads(result.stdout)
assert result.returncode == 2 and guard['status'] == 'BLOCKED_RAW_PARITY' and not guard['mutated']
assert all(sha(path) == before[str(path.relative_to(repo))] for path in context_paths)
assert not (repo / 'outputs/release/v26-s2-pre/seal-v279').exists()
assert not (repo / 'outputs/release/v26-s2-pre/final-build-v279').exists()
assert not (bus / 'C/v27C-S2-seal-v279.json').exists()
assert 'v27C-G1d-dossier' not in (work / 'seal-s2-v279.py').read_text()
assert "'date_table': False" in (work / 'seal-s2-v279.py').read_text()
build = (work / 'build-s2-final-v279.py').read_text()
assert "v27C-S3-seal-v278.json" in build and "free / 2**30 >= 95" in build
assert "2026-11-16T22:00:00+07:00" in build and 'mac-model.lockdir' in build
assert "['docker', 'ps', '-q']" in build
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
    'scope': 'Preparation only: ten selected raw checker routes, two aggregate selections, S2-specific seal/build/K5 sources and missing-parity refusal. Successful final paths unexecuted.',
    'selections': selections, 'scripts': {name: sha(work / name) for name in scripts},
    'raw_routing_checks': 10, 'aggregate_routing_checks': 2,
    'missing_parity_exit': result.returncode, 'missing_parity_log_sha256': sha(log),
    'contexts_unchanged': before, 'separate_checker': True, 'model_loaded': False,
    'source_changed': False, 'image_approved': False, 'ship_approved': False}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'verdict': 'GO', 'raw_routes': 10, 'aggregate_routes': 2,
    'missing_parity_refused': True, 'image_approved': False}))
