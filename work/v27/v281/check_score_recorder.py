"""Review score ledger transaction before any new actual user score arrives."""
import ast
from common import ROOT, HERE, sha, write, now
source = (HERE / 'record_score.py').read_text(); ast.parse(source)
assert "assert not score_path.exists() and not dest.exists()" in source
assert "'submission_timestamp': None" in source and "'budget_debit': 1" in source
assert "after.count(marker) == 1" in source and "'one_debit_verified': True" in source
assert 'flock' in source and 'os.replace' in source and "'PUBLIC-BUDGET.before.md'" in source
assert 'kernels_push' not in source and 'LB2A' not in source and 'A2LB' not in source
log = (HERE / 'score-record-tests.log').read_text()
assert 'Ran 2 tests' in log and log.rstrip().endswith('OK')
write(ROOT / 'outputs/handoff/v22/C/v27C-v281-score-recorder-preparation.json', {
    'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True,
    'source_sha256': sha(HERE / 'record_score.py'), 'test_log_sha256': sha(HERE / 'score-record-tests.log'),
    'tests': 2, 'score_recorded': False, 'scope': 'Recorder preparation; requires actual explicit user score'})
print('GO score recorder preparation; no score or debit recorded')
