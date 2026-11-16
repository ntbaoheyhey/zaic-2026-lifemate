"""Independent source/policy review of the optional scoped access repair."""
import ast
from common import ROOT, HERE, sha, write, now

script = HERE / 'parity_private_grants.py'
source = script.read_text()
tree = ast.parse(source)
assert 'Only actual403 permits a grant' in source
assert 'Policy changed since diagnosis' in source
assert 'plan_checker_sha256' in source and 'account_allowed' in source
assert "new - old == {('CANONICAL_ROLE_VIEWER', 'user', str(target.user_id))}" in source
assert "after['owner'] == row['before']['owner']" in source
assert "assert target_id and before.get('owner')" in source
assert 'CANONICAL_ROLE_EDITOR' in source and '5572999' in source
assert not any(term in source for term in ('kernels_push', 'set_public', 'CANONICAL_ROLE_OWNER'))
sets = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute) and node.func.attr == 'set_iam_policy']
assert len(sets) == 1
test = (HERE / 'private-grants-tests.log').read_text()
assert 'Ran 5 tests' in test and test.rstrip().endswith('OK')
learn = (ROOT / 'research/lifemate/v27-LEARN.md').read_text()
assert 'V28.1 parity private-access preparation' in learn
write(ROOT / 'outputs/handoff/v22/C/v27C-v281-private-grants-preparation.json', {
    'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True,
    'source_sha256': sha(script), 'test_sha256': sha(HERE / 'test_private_grants.py'),
    'tests_log_sha256': sha(HERE / 'private-grants-tests.log'), 'tests': 5,
    'scope': 'Host scoped-viewer preparation only; no actual access/launch approval', 'IAM_mutations': 0})
print({'verdict': 'GO', 'tests': 5, 'IAM_mutations': 0})
