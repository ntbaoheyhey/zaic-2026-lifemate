"""Independently verify S2 operation adaptation and refuse absent final evidence."""
import ast
import copy
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
work, bus = repo / 'work/v27', repo / 'outputs/handoff/v22/C'
load = lambda path: json.loads(Path(path).read_text())
sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
target = bus / 'v27C-S2-archive-operations-prepared-v279.json'
assert not target.exists()
preparation_path = work / 's2-archive-operations-v279-preparation.json'
preparation = load(preparation_path)
assert preparation['status'] == 'PREPARED_REQUIRE_SEPARATE_REVIEW' and len(preparation['scripts']) == 10
trees, scripts = {}, {}
for item in preparation['scripts']:
    source, path = work / item['source'], work / item['target']
    assert sha(source) == item['source_sha256'] and sha(path) == item['target_sha256']
    value = path.read_text()
    assert 'outputs/release/v27-s3' not in value and 'v27C-S3' not in value
    assert 'context-v278' not in value and 'final-build-v278' not in value
    assert 'outputs/release/v26-s2-pre' in value
    trees[item['target']] = ast.parse(value)
    scripts[item['target']] = sha(path)
old_tree = ast.parse((work / 'checker/s3-content-v279.py').read_text())
functions = lambda tree: {node.name: ast.dump(node, include_attributes=False)
    for node in tree.body if isinstance(node, ast.FunctionDef)}
for name in ('fingerprint', 'classify'):
    assert functions(old_tree)[name] == functions(trees['checker/s2-content-v279.py'])[name]
prior_classification = load(bus / 'v27C-S3-C4-operations-prepared.json')
assert prior_classification['verdict'] == 'GO'
assert len(prior_classification['classification_boundary_checks']) == 13
assert prior_classification['scripts']['s3-content-v279.py'] == sha(work / 'checker/s3-content-v279.py')

config = load(repo / 'outputs/release/v26-s2-pre/context-v279/config/controller.json')
policy_checks = []
for name in ('checker/s2-static-v279.py', 'checker/s2-final-v279.py'):
    policies = [node for node in ast.walk(trees[name]) if isinstance(node, ast.Assert)
        and "flags['recover_empty_search']" in ast.unparse(node)]
    assert len(policies) == 1
    expression = compile(ast.Expression(body=policies[0].test), name, 'eval')
    assert eval(expression, {}, {'flags': config['flags'], 'config': config})
    failures = 0
    for key, value in [('recover_empty_search', False), ('date_table', True),
                       ('untranslated_fallback', True), ('max_recovery_calls', 1)]:
        changed = copy.deepcopy(config)
        if key == 'max_recovery_calls':
            changed[key] = value
        else:
            changed['flags'][key] = value
        assert not eval(expression, {}, {'flags': changed['flags'], 'config': changed})
        failures += 1
    policy_checks.append({'script': name, 'real_policy_pass': True, 'wrong_policy_rejections': failures})
final = (work / 'checker/s2-final-v279.py').read_text()
for required in ('v27C-S2-scored-reference-v279.json', 'v27C-S2-context-v279.json',
                 'outputs/public/v26d-f4-public-recovery-03-public.jsonl',
                 "selection_path == release / 'qualification-rescue-v279/receipt.json'",
                 "collection['plan_sha256']", "collection['notebook_sha256']",
                 'materialized-release-before-seal.json', "read_rows(reference_path, timed=False)"):
    assert required in final
assert 'v26a-g1d-first' not in final and '57.65' not in final and 'G1d-dossier' not in final
score = load(bus / 'v27C-S2-scored-reference-v279.json')
assert score['verdict'] == 'GO' and score['separate_checker'] and len(score['negative_checks']) == 6
assert score['rows'][0]['user_reported_score'] == 55.62 and not score['new_measurement']
for name, pin in score['evidence'].items():
    assert sha(repo / name) == pin
driver = (work / 's2-smoke-driver-v279.py').read_text()
assert 's2-vm-v279.py' in driver and 's2-cpu3-v279.py' in driver and 'finally:' in driver
vm = (work / 's2-vm-v279.py').read_text()
cpu = (work / 's2-cpu3-v279.py').read_text()
export = (work / 'export-s2-v279.py').read_text()
assert 'mac-model.lockdir' in vm and 'mac-model.lockdir' in cpu
assert "['docker', 'ps', '-q']" in vm and "'restore_after_cpu_smoke': True" in vm
assert "'MemoryMiB': 32768, 'SwapMiB': 8192" in vm
assert "'lifemate-v27-s2pre-cpu3'" in cpu and "'--network', 'none'" in cpu
assert '2026-11-16T22:00:00+07:00' in cpu and '2026-11-16T22:00:00+07:00' in export
assert 'v27C-S2-cpu3-independent-review.json' in export and 'free/2**30>=95' in export
assert 'zac2026_lifemate_v27_s2pre.tar.gz' in export

contexts = [repo / 'outputs/release/v26-s2-pre/context-v279/release.json',
            repo / 'outputs/release/v27-s3/context-v278/release.json']
before = {str(path.relative_to(repo)): sha(path) for path in contexts}
assert all(load(path)['status'] == 'qualification' for path in contexts)
guards = []
for name, status, options in [
    ('s2-tar-scan-v279.py', 'AWAIT_EXACT_SEALED_S2_ARCHIVE', ['--repo', str(repo)]),
    ('s2-k3-import-v279.py', 'AWAIT_ARCHIVE_AND_RAW_SCAN', []),
    ('s2-static-v279.py', 'AWAIT_SEALED_S2_IMAGE', []),
    ('s2-content-v279.py', 'AWAIT_EXACT_ARCHIVE_CONTENT_EVIDENCE', []),
    ('s2-final-v279.py', 'AWAIT_EXACT_S2_C4_EVIDENCE', []),
]:
    log = work / 'checker' / (name.removesuffix('.py') + '-missing-evidence.log')
    assert not log.exists()
    result = subprocess.run([sys.executable, str(work / 'checker' / name), *options, '--execute'],
        cwd=repo, capture_output=True, text=True, timeout=30)
    with log.open('x') as stream:
        stream.write(result.stdout + result.stderr)
    record = json.loads(result.stdout)
    assert result.returncode == 2 and record['status'] == status and record['missing']
    assert record['mutated'] is False
    assert not record.get('ship_approved', False) and not record.get('image_approved', False) and not record.get('archive_approved', False)
    assert all(sha(path) == before[str(path.relative_to(repo))] for path in contexts)
    guards.append({'script': name, 'exit_code': 2, 'status': status, 'log_sha256': sha(log)})
assert not (repo / 'outputs/release/v26-s2-pre/final-build-v279').exists()
assert not (bus / 'v27C-S2-final-v279.json').exists()
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
    'scope': 'Prepared S2 operations only; exact successful image/archive/C4 paths unexecuted.',
    'scripts': scripts, 'preparation_sha256': sha(preparation_path),
    'content_classification_functions_unchanged': True,
    'retained_classification_boundaries': 13, 'config_policy_checks': policy_checks,
    'scored_reference_checker_sha256': sha(bus / 'v27C-S2-scored-reference-v279.json'),
    'missing_evidence_guards': guards, 'contexts_unchanged': before,
    'separate_checker': True, 'model_loaded': False, 'source_changed': False,
    'image_approved': False, 'ship_approved': False, 'script_sha256': sha(Path(__file__))}
with target.open('x') as stream:
    json.dump(report, stream, indent=2)
    stream.write('\n')
print(json.dumps({'verdict': 'GO', 'prepared_scripts': len(scripts),
    'policy_wrong_cases_rejected': sum(row['wrong_policy_rejections'] for row in policy_checks),
    'missing_evidence_guards': len(guards), 'image_approved': False}))
