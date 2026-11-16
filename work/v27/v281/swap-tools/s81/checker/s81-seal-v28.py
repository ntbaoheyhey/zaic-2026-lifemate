"""Independently re-derive the sealed context from original source and raw parity."""
import sys as _route_sys
from pathlib import Path as _RoutePath
_route_root = _RoutePath(__file__).resolve().parents[6]
_route_sys.path[:0] = [str(_route_root / p) for p in ('work/v27/v281/swap-tools/s81', 'work/v27/v281', 'work/v27', 'work/v27/checker', '.worktrees/ship/scripts', '.worktrees/ship/src')]
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[6]
sys.path[:0] = [str(root / 'work/v27'), str(root / '.worktrees/ship/scripts'), str(root / '.worktrees/ship/src')]
from lifemate.run_io import atomic_json
from v20_g1_evaluate import verify_files
from v22_release_reproduction import verify
from v24_release_collect import verify_model
from v28_release_seal import aggregate, qualification

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
out = root / 'outputs/release/v28-s81'
context = out / 'context-v279'
source = root / 'work/v27/v281/qualification/s81/source'
before = load(out / 'seal-v279/materialized-release-before-seal.json')
release = load(context / 'release.json')
context_review_path = root / 'outputs/handoff/v22/C/v27C-s81-context-v279.json'
context_review = load(context_review_path)
assert context_review['verdict'] == 'GO' and context_review['separate_checker']
assert sha(out / 'seal-v279/materialized-release-before-seal.json') == context_review['release_sha256']
assert sha(source / 'release.json') == context_review['qualified_release_sha256']
review = load(root / 'outputs/handoff/v22/C/v27C-s81-full-parity-v281.json')
assert review['verdict'] == 'GO' and review['separate_checker'] and review['timing_ship_gate_authorized']
assert not review['producer_metrics_read']
parity_path = root / review['parity_report']
assert sha(parity_path) == review['parity_sha256']
parity = load(parity_path)
qualification(before, (source / 'release.json').read_bytes(), parity)
expected = json.loads(json.dumps(before))
evidence = {
    'qualification/release.json': (source / 'release.json').read_bytes(),
    'qualification/parity.json': (json.dumps(aggregate(parity, sha(parity_path)), indent=2) + '\n').encode(),
}
for name, raw in evidence.items():
    assert (context / name).read_bytes() == raw
    expected['source_sha256'][name] = hashlib.sha256(raw).hexdigest()
expected.update(status='sealed', qualification={
    'release': 'qualification/release.json', 'parity': 'qualification/parity.json',
    'samples': 634, 'p50_identical': parity['p50']['identical'],
    'p50_permitted_prefixes': parity['p50']['permitted_hard_timeout_prefixes'],
    'p30_deadline_prefixes': len(parity['p30']['deadline_prefixes']),
    'notebook_predictions_identical': 317,
})
assert release == expected
config = load(context / 'config/controller.json')
assert config['max_recovery_calls'] == 3
assert config['flags'] == {'recover_empty_search': True, 'date_table': True, 'untranslated_fallback': False}
verify_files(context, release['source_sha256'])
assert verify(context, release)['complete_attachable']
sys.dont_write_bytecode = True
sys.path[:0] = [str(context / 'package/scripts'), str(context / 'package/src')]
from v22_release_entrypoint import verify_release
assert verify_release(context)['status'] == 'sealed'
for model, record in release['models'].items():
    verify_model(context / 'package/models' / model, record)
target = root / 'outputs/handoff/v22/C/v27C-s81-seal-v279.json'
assert not target.exists()
record = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
          'scope': 'Sealed s81 context only; final image K1-K5/K5b and C4 still required.',
          'source_commit': release['source_commit'], 'release_sha256': sha(context / 'release.json'),
          'source_files': len(release['source_sha256']), 'models_rehashed': True,
          'qualified_release_sha256': sha(source / 'release.json'),
          'full_parity_report_sha256': sha(parity_path), 'separate_checker': True,
          'producer_metrics_read': False, 'image_approved': False, 'VK2_done': False}
atomic_json(target, record)
print(json.dumps(record))
