"""Re-derive G1d c1440 from raw records, independently of the producer selector."""
import argparse
import base64
import copy
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from lifemate.run_io import atomic_json
from v22_assets import expand_assets
from v26a_kaggle import current_review, sealed
from v26a_score import checked_collection
from v26a_training_plan import sha
from v27a_final_a152 import checked_public

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('mode', choices=['checkpoint', 'plans'])
args = parser.parse_args()
load = lambda p: json.loads(Path(p).read_text())
stage = root / 'work/v27/retained-g1d-c1440'
source = root / 'outputs/kaggle/v26a-g1d-final-01'
training, pre, _ = sealed(source / 'launch')
current_review(root, training)
raw = source / 'collected'
collection = checked_collection(raw, training['job'])
final_path = root / 'outputs/handoff/v22/C/v27C-g1d-final-checkpoint.json'
final = load(final_path)
assert final['verdict'] == 'GO' and final['sources_seen'] == 2600
assert final['collection_sha256'] == sha(raw / 'collection.json')
assert final['training_plan_sha256'] == pre['plan_sha256']
record_path = raw / 'fit/checkpoints/c00001440/training.json'
provenance_path = record_path.with_name('input-provenance.json')
record, provenance = load(record_path), load(provenance_path)
state, end = record['state'], load(raw / 'fit/training-finished.json')['state']
assert [state[k] for k in ('epoch', 'cursor', 'sources_seen', 'updates', 'attempted_updates', 'skips')] == [0, 1440, 1440, 360, 360, 0]
assert state['nonfinite_loss'] is False and state['nonfinite_gradient'] is False
assert state['fingerprint'] == end['fingerprint']
assert 0 < state['training_seconds'] <= end['training_seconds']
assert record['epoch_end'] is False and record['final_all_data'] is True
assert provenance['job'] == training['job'] and provenance['file_pins'] == training['pins']
assert provenance['g1_review'] == training['g1_review']
spec = copy.deepcopy(load(raw / 'g1-spec.json'))
assert provenance['base_pins'] == spec['base_sha256']
spec.update(adapter_sha256=record['adapter_sha256'], checkpoint_record_sha256=sha(record_path),
            training_provenance_sha256=sha(provenance_path))
binding = copy.deepcopy(final['binding'])
binding.update(mode='retained', sources_seen=1440, prefix='fit/checkpoints/c00001440',
    checkpoint_record_sha256=sha(record_path), training_provenance_sha256=sha(provenance_path),
    retained_from_complete_sources=2600)
binding.pop('spec_sha256')
evidence = load(stage / 'evidence.json')
assert evidence['spec'] == spec and evidence['binding'] == binding
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
    'job': training['job'], 'sources_seen': 1440, 'binding': binding,
    'evidence_sha256': sha(stage / 'evidence.json'), 'collection_sha256': sha(raw / 'collection.json'),
    'record_sha256': sha(record_path), 'adapter_sha256': record['adapter_sha256'],
    'producer_metrics_read': False, 'weights_downloaded': False}
if args.mode == 'checkpoint':
    target = root / 'outputs/handoff/v22/C/v27C-g1d-c1440-checkpoint.json'
    report['scope'] = 'Finite retained middle checkpoint in a completed G1d trajectory; no public/A152 result.'
else:
    public_path = root / 'outputs/kaggle/v26a-g1d-c1440-public-01/launch'
    a152_path = root / 'outputs/kaggle/v26a-g1d-c1440-a152-01/launch'
    public, pp, _ = sealed(public_path)
    a152, ap, _ = sealed(a152_path)
    current_review(root, public)
    current_review(root, a152)
    measured = pp['checkpoint_spec']
    assert public['g1_checkpoint'] == a152['g1_checkpoint'] == binding
    assert {k: v for k, v in measured.items() if k != 'controller'} == {k: v for k, v in spec.items() if k != 'controller'}
    assert measured == ap['checkpoint_spec'] == checked_public(root, a152)
    reference, _, _ = sealed(root / 'outputs/kaggle/v26a-g1d-final-public-01/launch')
    assert measured['controller'] == load(root / 'outputs/kaggle/v26a-g1d-final-public-01/launch/cpu-preflight.json')['checkpoint_spec']['controller']
    for name, raw64 in reference['files'].items():
        if name not in {'spec.json', 'reference.json'}:
            assert public['files'][name] == raw64
    expanded = expand_assets(a152, a152_path.parent / 'shared-assets')
    for plan in (public, expanded):
        assert plan['training'] is False
        assert not any('scoring' in n or n.startswith('pools/') for n in plan['pins'])
        for name, raw64 in plan['files'].items():
            assert hashlib.sha256(base64.b64decode(raw64, validate=True)).hexdigest() == plan['pins'][name]
    assert all(expanded['files'][n] == raw64 for n, raw64 in public['files'].items())
    assert public['hard_wall_seconds'] == 11520 and a152['hard_wall_seconds'] == 5400
    assert pp['samples'] == 634 and ap['samples'] == 152
    assert (public_path / 'input/public-worker.py').read_bytes() == (root / 'outputs/kaggle/v26a-g1d-final-public-01/launch/input/public-worker.py').read_bytes()
    report.update(public_job=public['job'], a152_job=a152['job'],
        public_plan_sha256=sha(public_path / 'plan.local.json'), a152_plan_sha256=sha(a152_path / 'plan.local.json'),
        public_files_rehashed=len(public['files']), A152_files_rehashed=len(expanded['files']),
        scope='Raw retained checkpoint and exact public/A152 transport; live admission still required.')
    target = root / 'outputs/handoff/v22/C/v27C-g1d-c1440-plans.json'
assert not target.exists()
atomic_json(target, report)
print(json.dumps({'mode': args.mode, 'verdict': 'GO', 'sources_seen': 1440}))
