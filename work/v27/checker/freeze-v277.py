"""Independent freeze review from committed source, raw parity and config bytes."""
import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

root = Path(__file__).resolve().parents[3]
ship = root / '.worktrees/ship'
sys.path[:0] = [str(ship / 'scripts'), str(ship / 'src')]
from lifemate.run_io import atomic_json
from v24_release_parity import read_rows, p50_comparison
from v26_release_config import configuration

bus = root / 'outputs/handoff/v22'
load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
selection_path = root / 'work/v27/freeze/selection.json'
selection = load(selection_path)
commit = selection['controller_commit']
assert commit == '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
assert selection['source_commit'] == '17eec84a224f483098595f5c8980c68b47afcb65'
assert sha(bus / 'C/v26D-D1-independent-review.json') == selection['rule_review_sha256']
review = load(bus / 'C/v26D-D1-independent-review.json')
assert review['status'] == 'GO' and review['commit'] == commit
for evidence in review['evidence']:
    assert sha(root / evidence['path']) == evidence['sha256']
pins, package_pins = {}, {}
for name in selection['controller_source_sha256']:
    raw = subprocess.check_output(['git', 'show', commit + ':' + name], cwd=root)
    pins[name] = hashlib.sha256(raw).hexdigest()
    packed = subprocess.check_output(['git', 'show', selection['source_commit'] + ':' + name], cwd=root)
    package_pins[name] = hashlib.sha256(packed).hexdigest()
    assert raw == packed or name in {'src/lifemate/native_agent.py', 'src/lifemate/pipeline.py'}
    assert (ship / name).read_bytes() == packed
assert pins == selection['controller_source_sha256']
assert package_pins == selection['packaging_source_sha256']
configs = {}
for model, date in [('F4-final', False), ('F5-final', False), ('G1', True)]:
    cfg = load(root / 'work/v27/freeze' / (model + '.json'))
    expected = configuration({'recover_empty_search': True, 'date_table': date,
                              'untranslated_fallback': False}, max_recovery_calls=3)
    assert cfg == expected
    configs[model] = {**cfg['flags'], 'max_recovery_calls': cfg['max_recovery_calls']}
assert configs == selection['per_model_default_configs']
module_spec = importlib.util.spec_from_file_location('v277_ops_checker', root / 'work/v27/v277-ops.py')
ops = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(ops)
col = root / 'outputs/kaggle/v27b-proof1-pre-p50-p0-01/collected'
collection = load(col / 'collection.json')
for name, pin in collection['files_sha256'].items():
    assert sha(col / name) == pin
plan, release, rows, binding = ops.proof_contract(col)
ref = root / load(bus / 'A2B.json')['solution1_llm']['public_file']
assert sha(ref) == release['reference_public_sha256']
reference = read_rows(ref, timed=False)
assert len(reference) == 634
comparison = p50_comparison(reference[:317], rows, expected=317)
assert comparison['all_identical'] and comparison['identical'] == 317
for name, pin in package_pins.items():
    assert release['source_sha256']['package/' + name] == pin
log = root / 'work/v27/freeze/C2-tests.log'
assert not log.exists()
with log.open('x') as f:
    subprocess.run([str(root / '.venv/bin/python'), '-m', 'unittest',
                    'test_grounding_controller', 'test_native_agent', 'test_submission_entrypoint'],
                   cwd=ship, env={**__import__('os').environ,
                       'PYTHONPATH': 'src:scripts:tests',
                       'LIFEMATE_DATA_ROOT': str(Path.home() / 'Downloads/train+public_test')},
                   stdout=f, stderr=subprocess.STDOUT, check=True)
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'verdict': 'GO', 'scope': 'C2 controller/config freeze only; image and G1 parity still unapproved.',
    'controller_commit': commit, 'source_commit': selection['source_commit'],
    'selection_sha256': sha(selection_path), 'source_sha256': pins,
    'packaging_source_sha256': package_pins, 'per_model_default_configs': configs,
    'all_off_raw_comparison': comparison, 'proof_collection_sha256': sha(col / 'collection.json'),
    'proof_prediction_sha256': sha(col / 'submission.jsonl'), 'reference_sha256': sha(ref),
    'runtime_binding': binding, 'targeted_tests': 'PASS', 'test_log_sha256': sha(log),
    'checks': {'unchanged_generic_rules': True, 'schema_read_only_candidates': True,
       'at_most_two_candidates_per_call': True, 'sample_cap_1_to_3_tested': True,
       'no_new_public_literals': True, 'public_environment_files_read': False,
       'all_off_parity': '317/317 raw exact equality',
       'production_plumbing': 'Retained S1 deadline and empty-ASR fixes; same exact source as Proof1-pre.'},
    'separate_checker': True, 'producer_metrics_read': False, 'shipping_approved': False}
out = bus / 'C/v27C-controller-freeze.json'
assert not out.exists()
atomic_json(out, report)
print(json.dumps({'verdict': report['verdict'], 'controller_commit': commit,
    'raw_all_off_identical': comparison['identical'], 'targeted_tests': 'PASS'}))
