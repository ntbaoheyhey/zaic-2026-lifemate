"""Decode the complete G1g first-public transport and rebind its raw pilot."""
import base64
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from v26a_kaggle import sealed, current_review
from v26a_public import checkpoint_evidence, passed_pilot_checkpoint
from v26a_score import checked_collection
from v26a_measure import OVERLAYS
from v26a_training_plan import sha

job = 'v26a-g1g-first-public-01'
launch = root / 'outputs/kaggle' / job / 'launch'
public, pre, _ = sealed(launch)
current_review(root, public)
training_dir = root / 'outputs/kaggle/v26a-g1g-pilot-01'
training, _, _ = sealed(training_dir / 'launch')
collection = checked_collection(training_dir / 'collected', training['job'])
gate = passed_pilot_checkpoint(root, training,
    root / 'work/v27/checker/g1g-pilot/pilot.json', root / 'work/v27/checker/g1g-pilot/parent.json')
raw_spec, binding = checkpoint_evidence(training, training_dir / 'collected', collection, verified_gate=gate)
cpath = root / 'outputs/handoff/v22/C/v27C-g1g-pilot.json'
cpilot = json.loads(cpath.read_text())
assert cpilot['verdict'] == 'GO' and cpilot['binding'] == binding
assert all(public['g1_checkpoint'][k] == v for k, v in binding.items())
spec = json.loads(base64.b64decode(public['files']['spec.json']))
assert {k: v for k, v in spec.items() if k != 'controller'} == {k: v for k, v in raw_spec.items() if k != 'controller'}
commit = '453ae9f1f3cafd4485cefbbfa2f75db458786f77'
for name, encoded in public['files'].items():
    raw = base64.b64decode(encoded, validate=True)
    assert hashlib.sha256(raw).hexdigest() == public['pins'][name]
    if name in OVERLAYS:
        assert raw == subprocess.check_output(['git', 'show', commit + ':' + name], cwd=root)
assert (launch / 'input/public-worker.py').read_bytes() == (root / 'outputs/kaggle/v26a-g1d-first-public-01/launch/input/public-worker.py').read_bytes()
assert spec['controller']['recover_empty_search'] is True and spec['controller']['date_table'] is True
assert spec['controller']['untranslated_fallback'] is False and spec['controller']['max_recovery_calls'] == 3
assert public['training'] is False and public['hard_wall_seconds'] == 11520 and pre['samples'] == 634
assert training['init_spec']['job'] == 'v22a-f5-seg02-r02'
target = root / 'outputs/handoff/v22/C/v27C-g1g-first-plan.json'
assert not target.exists()
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO', 'job': job,
    'scope': 'Exact c284 pilot, public transport and controller; no public result or final ship approval.',
    'plan_sha256': sha(launch / 'plan.local.json'), 'source_files_rehashed': len(public['files']),
    'pilot_checker_sha256': sha(cpath), 'raw_collection_sha256': sha(training_dir / 'collected/collection.json'),
    'controller_commit': commit, 'sources_seen': binding['sources_seen'], 'seed': 2,
    'A152_earlier_checkpoint_delta': gate['value'] - gate['parent_value'],
    'matched_recovery_date_A152_pending': True, 'producer_metrics_reused': False}
target.write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report))
