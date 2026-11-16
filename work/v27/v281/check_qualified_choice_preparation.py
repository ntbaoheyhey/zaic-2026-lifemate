"""Separate preparation check: retain existing gates and the15-job wait."""
import ast
from common import ROOT, HERE, load, sha, write, now
from submission_wait import select_jobs

wait_path = ROOT / 'outputs/handoff/v22/C/v27C-v281-wait-submissions-preparation-r02.json'
wait = load(wait_path)
prior = load(ROOT / 'outputs/handoff/v22/C/v27C-v281-final-preparation.json')
parity = load(ROOT / 'outputs/handoff/v22/C/v27C-v281-parity-collection-preparation.json')
assert all(r['verdict'] == 'GO' and r['separate_checker'] for r in (wait, prior, parity))
old = HERE / 'user-wait-history/model_choice-v281-before-qualified-choice.py'
assert sha(old) == wait['source_sha256']['model_choice.py']
assert sha(HERE / 'submission_wait.py') == wait['source_sha256']['submission_wait.py']
assert sha(HERE / 'swap_policy.py') == prior['source_sha256']['swap_policy.py']
assert sha(HERE / 'aggregate_parity.py') == parity['source_sha256']['aggregate_parity.py']
for key, pin in prior['C4_checker_sha256'].items():
    assert sha(HERE / f'swap-tools/{key}/checker/{key}-final-v281.py') == pin
expected = old.read_text().replace('from submission_wait import require_all_terminal\n',
    'from submission_wait import require_all_terminal\nfrom qualified_choice import qualified_leaderboard\n')
expected = expected.replace('    rows, best = leaderboard()\n',
    '    rows, best = leaderboard()\n    rows, best = qualified_leaderboard(rows)\n')
expected = expected.replace('score>=58.83 and numeric timing<=1/<=70;',
    'score>=58.83 with independent full-parity GO and numeric timing<=1/<=70;')
assert (HERE / 'model_choice.py').read_text() == expected
for name in ('qualified_choice.py', 'model_choice.py', 'final_handoff.py', 'test_qualified_choice.py'):
    ast.parse((HERE / name).read_text())
code = (HERE / 'qualified_choice.py').read_text()
for fragment in ("review['separate_checker'] is True", "review['parity_sha256'] == sha(report_path)",
                 "pins['raw_checker_sha256'] == sha(raw)", "review['timing_exception_user_approved'] is False",
                 'identity, timing = decision(report', "actual['final_eligible'] = actual['parity_qualified']"):
    assert fragment in code
log = HERE / 'qualified-choice-tests.log'
assert 'Ran 19 tests' in log.read_text() and log.read_text().rstrip().endswith('OK')
assert len(select_jobs(load(HERE / 'parity-registry.json')['jobs'])) == 15
assert not (HERE / 'model-choice.json').exists() and not (HERE / 'swap-freeze.json').exists()
assert not load(ROOT / 'outputs/handoff/v22/A2B.json').get('final_llm')
learn = (ROOT / 'research/lifemate/v27-LEARN.md').read_text()
assert 'V28.1 complete P50p0 diagnosis RESULT18:24' in learn
target = ROOT / 'outputs/handoff/v22/C/v27C-v281-qualified-choice-preparation.json'
assert not target.exists()
write(target, {'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True,
    'prior_wait_preparation_sha256': sha(wait_path), 'all15_wait_unchanged': True,
    'score_policy_aggregate_and_C4_unchanged': True, 'tests': 19, 'test_log_sha256': sha(log),
    'source_sha256': {name: sha(HERE / name) for name in ('qualified_choice.py', 'model_choice.py', 'final_handoff.py', 'test_qualified_choice.py')},
    'scope': 'Final choice uses the existing independent full-parity verdict after all15 raw reviews; no actual choice or ship approval.'})
print({'verdict': 'GO', 'tests': 19, 'all15_wait_unchanged': True, 'actual_choice_done': False})
