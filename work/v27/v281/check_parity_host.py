"""Separate source/readiness review for host transport; no actual GPU result GO."""
import ast
import json
from common import ROOT, HERE, load, sha, write, now

names = ['prepare_parity.py', 'parity_admission.py', 'parity_contract.py', 'finalize_parity.py',
         'check_parity_source.py', 'check_parity_plan.py', 'parity_access.py', 'launch_parity.py',
         'check_parity_launch.py', 'test_parity_host.py']
sources = {n: (HERE / n).read_text() for n in names}
for name, source in sources.items():
    ast.parse(source); compile(source, name, 'exec')
    assert not any(x in source for x in ('V27LB', 'LB2A', 'A2LB', 'V27B-NOW'))
    if name != 'launch_parity.py':
        assert 'kernels_push(' not in source
admission = sources['parity_admission.py']
assert 'kaggle_claims.live_admission(' in admission and 'next_deadline=FINISH' in admission
assert "claim.get('v281_parity')" in admission and "evidence['inventory_gpu_jobs']" in admission
assert 'quota < required' in admission and '+ physical + 1.0' in admission
assert 'return (7200, 4) if shard == 1 else (9000, 5)' in admission
launcher = sources['launch_parity.py']
assert launcher.count('kernels_push(') == 1
assert launcher.index("'push-attempt.json'") < launcher.index('kernels_push(')
assert 'with edit_claims(' in launcher and 'observe_remote_status(' in launcher
assert "assert not target.exists()" in launcher and 'budget(stamp, plan)' in launcher
assert "'access-checker/access.json'" in launcher and 'share(api, owner' in launcher
assert "'source_sha256'" in launcher and 'sha(HERE / filename) == pin' in launcher
source = sources['check_parity_source.py']
assert 'frozen[\'source_sha256\']' in source and 'hashlib.sha256(raw).hexdigest() == pin' in source
assert "release['models'] == exported['models']" in source and "sha(ROOT / pr['file'])" in source
assert 'score >=' not in '\n'.join(sources.values())
learn = (ROOT / 'research/lifemate/v27-LEARN.md').read_text()
assert 'V28.1 parity transport and admission preparation' in learn
assert 'V28.1 shard-specific parity caps' in learn
log = (HERE / 'parity-host-tests-r03.log').read_text()
assert 'Ran 7 tests' in log and log.rstrip().endswith('OK') and 'skipped' not in log
record = {'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True,
    'source_sha256': {n: sha(HERE / n) for n in names},
    'tests_log_sha256': sha(HERE / 'parity-host-tests-r03.log'), 'tests': 7, 'skips': 0,
    'p1_history_sha256': sha(HERE / 'p1-timing-history.log'), 'caps': {'p1': [7200,4], 'p0_notebook': [9000,5]},
    'claims_source_sha256': sha(ROOT / 'scripts/kaggle_claims.py'),
    'scope': 'Host preparation only; actual source/plan/access checks and locked live admission remain mandatory',
    'producer_metrics_read': False, 'GPU_jobs_started': False}
write(ROOT / 'outputs/handoff/v22/C/v27C-v281-parity-host-preparation-r02.json', record)
print(json.dumps({'verdict': 'GO', 'tests': 7, 'scope': record['scope']}))
