"""Separate review of raw-result adapters and timing/identity acceptance scope."""
import ast
import json
from common import ROOT, HERE, sha, write, now
from derive_parity_collection import derive

for name, expected in derive().items():
    assert (HERE / name).read_text() == expected
names = ['collect_parity.py', 'check_parity_result.py', 'aggregate_parity.py', 'public_handoff.py', 'test_parity_results.py']
for name in names:
    raw = (HERE / name).read_text(); ast.parse(raw); compile(raw, name, 'exec')
    assert 'timing_authority(' not in raw and 'c720-timing-decision' not in raw
    assert 'kernels_push(' not in raw and 'LB2A' not in raw and 'A2LB' not in raw
aggregation = (HERE / 'aggregate_parity.py').read_text()
assert 'p50_v28(' in aggregation and 'p30_comparison(' in aggregation and 'env.call(' in aggregation
assert 'env.get_state_hash() == row[\'state_hash\']' in aggregation
assert "'timing_ship_gate_authorized': timing" in aggregation
assert "'timing_exception_user_approved': False" in aggregation
handoff = (HERE / 'public_handoff.py').read_text()
assert 'raw.all_scored()' in handoff and "< 98" in handoff and "'budget_debit': 0" in handoff
assert "review['delivery_verdict'] == 'GO'" in handoff
log = (HERE / 'parity-result-tests.log').read_text()
assert 'Ran 4 tests' in log and log.rstrip().endswith('OK')
assert 'V28.1 terminal parity and public handoff preparation' in (ROOT / 'research/lifemate/v27-LEARN.md').read_text()
write(ROOT / 'outputs/handoff/v22/C/v27C-v281-parity-collection-preparation.json', {
    'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True, 'producer_metrics_read': False,
    'source_sha256': {n: sha(HERE / n) for n in names}, 'tests': 4,
    'test_log_sha256': sha(HERE / 'parity-result-tests.log'),
    'scope': 'Result and public handoff preparation only; no unobserved output or parity approved'})
print('GO result collection, independent parity and public handoff preparation')
