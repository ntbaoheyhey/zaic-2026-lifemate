"""Review18:00 handoff and22:00 fallback without creating either decision."""
import ast
from common import ROOT, HERE, sha, write, now

for name in ('hard_fallback.py', 'final_handoff.py'):
    code = (HERE / name).read_text(); ast.parse(code)
    assert 'separate_checker' in code and 'C4_sha256' in code
    assert "'verdict'] == 'GO'" in code and 'sha256' in code and 'md5' in code
    assert 'docker' not in code.lower() or name == 'final_handoff.py'
fallback = (HERE / 'hard_fallback.py').read_text()
assert 'assert now() >= HARD' in fallback and 'allowed(now(), prior_key, failed)' in fallback
assert 'unrelated_historical_keys_preserved' in fallback and 'A2B-before-hard-fallback.json' in fallback
handoff = (HERE / 'final_handoff.py').read_text()
assert 'assert now() >= FREEZE' in handoff and 'v27C-v281-hard-fallback.json' in handoff
assert 'prior-v28-final-summary.md' in handoff and 'research/lifemate/v28-final-summary.md' in handoff
assert 'archive_repacked' in handoff and 'user_upload_or_portal_action_inferred' in handoff
tests = (HERE / 'hard-fallback-tests.log').read_text()
assert 'Ran 3 tests' in tests and tests.rstrip().endswith('OK')
assert not (HERE / 'hard-fallback.json').exists() and not (HERE / 'final-handoff').exists()
write(ROOT / 'outputs/handoff/v22/C/v27C-v281-handoff-preparation.json', {
    'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True, 'deadline_refusal_tests': 3,
    'source_sha256': {name: sha(HERE / name) for name in ('hard_fallback.py', 'final_handoff.py')},
    'scope': 'Handoff and hard-deadline fallback preparation only; no final model selected or tar handed',
    'archive_repacked': False, 'final_selected': False})
print({'verdict': 'GO', 'deadline_tests': 3, 'final_selected': False})
