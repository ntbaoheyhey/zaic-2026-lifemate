"""Independently review exact-score C4 changes and the scheduled choice guards."""
import ast
import json
import subprocess
import sys
from common import ROOT, HERE, load, sha, write, now

original = ROOT / 'work/v27/checker/c720-final-v28.py'
for key in ('s81', 's82', 's83'):
    folder = HERE / 'swap-tools' / key / 'checker'
    target = folder / (key + '-final-v281.py')
    record = load(folder / (key + '-final-derivation.json'))
    assert sha(original) == record['original_sha256'] and sha(target) == record['output_sha256']
    code = target.read_text(); ast.parse(code)
    assert 'timing_authority' not in code and '58.33' not in code
    assert 'preparation_receipt' not in code and 'scored-reference-v279' not in code
    assert f'v27C-{key}-score-v281.json' in code and f'v27C-{key}-full-parity-v281.json' in code
    for term in ('require_final_choice(', 'require_intake(', '>= 58.83', 'timeouts <= 1 and slow <= 70',
                 'bound_config(', 'verify_loaded_config(image, archive_config)', "'K3_checker': 'PASS'",
                 "'K5b_checker': 'PASS'", "raw['checksums_match']", 'comparison == parity[\'p50\']',
                 "records['parity']['raw_evidence']", "'timing_exception_user_approved': False"):
        assert term in code, (key, term)
    # Exercise the actual entry point only with all image/archive prerequisites absent.
    result = subprocess.run([sys.executable, str(target), '--execute'], cwd=ROOT, capture_output=True, text=True, timeout=30)
    log = HERE / (key + '-final-refusal.log'); assert not log.exists()
    log.write_text(result.stdout + result.stderr)
    assert result.returncode == 2 and not result.stderr
    report = json.loads(result.stdout); assert report['mutated'] is False and report['ship_approved'] is False
    assert not (ROOT / 'outputs/release' / ('v28-' + key)).exists()
for filename, count in [('swap-policy-tests.log', 3), ('choice-tests.log', 3)]:
    text = (HERE / filename).read_text()
    assert f'Ran {count} tests' in text and text.rstrip().endswith('OK')
policy = (HERE / 'swap_policy.py').read_text()
choice = (HERE / 'model_choice.py').read_text()
assert "assert now() >= FREEZE" in policy and "assert now() >= FREEZE" in choice
assert "current.get('final_llm')" in choice and 'unrelated_historical_keys_preserved' in choice
assert 'candidate(key) == reviewed[\'selected\']' in policy
assert not (HERE / 'model-choice.json').exists() and not (HERE / 'swap-intake.json').exists()
write(ROOT / 'outputs/handoff/v22/C/v27C-v281-final-preparation.json', {
    'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True,
    'source_sha256': {name: sha(HERE / name) for name in ('model_choice.py', 'swap_policy.py', 'derive_swap_final.py')},
    'C4_checker_sha256': {key: sha(HERE / 'swap-tools' / key / 'checker' / (key + '-final-v281.py')) for key in ('s81', 's82', 's83')},
    'tests': 6, 'actual_missing_C4_refusals': 3, 'score_recorded': False, 'final_selected': False,
    'scope': 'Conditional C4 and18:00 decision preparation only; every actual raw result and image proof remains required'})
print({'verdict': 'GO', 'tests': 6, 'C4_refusals': 3, 'final_selected': False})
