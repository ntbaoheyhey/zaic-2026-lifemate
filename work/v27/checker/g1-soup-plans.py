"""Re-derive each soup plan from both raw completed training outputs."""
import argparse
import base64
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(repo / 'scripts'), str(repo / 'src')]
from v22_assets import expand_assets
from v26a_kaggle import current_review, sealed
from v26a_public import checkpoint_evidence, passed_pilot_checkpoint
from v26a_score import checked_collection
from v26a_training_plan import sha
from v27a_final_a152 import checked_public
from lifemate.run_io import atomic_json

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('pair', choices=['ab', 'ac', 'dg', 'd-first-final'])
parser.add_argument('--attempt', type=int, default=1)
args = parser.parse_args()
pair = args.pair
slug = 'g1d-first-final' if pair == 'd-first-final' else f'g1{pair[0]}-g1{pair[1]}'
job = f'v26a-soup-{slug}-public-{args.attempt:02d}'
public_path = repo / 'outputs/kaggle' / job / 'launch'
a152_path = public_path.parent.parent / job.replace('-public-', '-a152-') / 'launch'
public, pp, _ = sealed(public_path)
a152, ap, _ = sealed(a152_path)
parent_worker = repo / f'outputs/kaggle/v26a-g1{pair[0]}-final-public-01/launch/input/public-worker.py'
assert (public_path / 'input/public-worker.py').read_bytes() == parent_worker.read_bytes()
current_review(repo, public)
current_review(repo, a152)
spec = json.loads(base64.b64decode(public['files']['spec.json']))
assert spec == pp['checkpoint_spec'] == ap['checkpoint_spec'] == checked_public(repo, a152)
assert spec['alpha'] == 1 and spec['soup']['method'] == 'uniform-merged-weights'
assert spec['soup']['coefficients'] == [0.5, 0.5]
inits, binding_pins = [], []
parents = [('d', 'final'), ('d', 'first')] if pair == 'd-first-final' else [(letter, 'final') for letter in pair]
for (letter, stage), given in zip(parents, [{k: v for k, v in spec.items() if k != 'soup'}, spec['soup']['second']], strict=True):
    bp = json.loads((repo / f'work/v27/final-wave/{letter}.json').read_text())
    public_parent, _, _ = sealed(repo / f'outputs/kaggle/v26a-g1{letter}-{stage}-public-01/launch')
    training_launch = repo / 'outputs/kaggle' / public_parent['g1_checkpoint']['job'] / 'launch'
    training, pre, _ = sealed(training_launch)
    current_review(repo, training)
    raw = training_launch.parent / 'collected'
    collection = checked_collection(raw, training['job'])
    gate = None
    if stage == 'first':
        pilot_check = json.loads((repo / 'outputs/handoff/v22/C/v27C-g1d-first-checkpoint.json').read_text())
        pilot_score, parent_score = repo / pilot_check['raw_pilot_score'], repo / pilot_check['raw_parent_score']
        assert sha(pilot_score) == pilot_check['raw_pilot_score_sha256']
        assert sha(parent_score) == pilot_check['raw_parent_score_sha256']
        gate = passed_pilot_checkpoint(repo, training, pilot_score, parent_score)
    raw_spec, evidence = checkpoint_evidence(training, raw, collection, verified_gate=gate)
    assert {k: v for k, v in given.items() if k != 'controller'} == {k: v for k, v in raw_spec.items() if k != 'controller'}
    checkpath = repo / f'outputs/handoff/v22/C/v27C-g1{letter}-{stage}-checkpoint.json'
    check = json.loads(checkpath.read_text())
    assert check['verdict'] == 'GO' and check['collection_sha256'] == sha(raw / 'collection.json')
    assert check['training_plan_sha256'] == pre['plan_sha256'] and check['sources_seen'] == (360 if stage == 'first' else 2600)
    assert given['controller'] == spec['controller']
    inits.append(training['init_spec'])
    binding_pins.append({'job': training['job'], 'collection_sha256': sha(raw / 'collection.json'),
                         'checker_sha256': sha(checkpath), 'adapter_sha256': given['adapter_sha256']})
assert inits[0] == inits[1]
expanded = expand_assets(a152, a152_path.parent / 'shared-assets')
for plan in (public, expanded):
    assert not plan['training'] and not any('scoring' in n or n.startswith('pools/') for n in plan['pins'])
    for name, encoded in plan['files'].items():
        assert hashlib.sha256(base64.b64decode(encoded, validate=True)).hexdigest() == plan['pins'][name]
assert all(expanded['files'][n] == raw for n, raw in public['files'].items())
assert expanded['files']['scripts/v26a_a152_worker.py'] == base64.b64encode((repo / 'scripts/v26a_a152_worker.py').read_bytes()).decode()
assert public['hard_wall_seconds'] == 11520 and a152['hard_wall_seconds'] == 5400
assert pp['samples'] == 634 and ap['samples'] == 152
assert public['paired_shard']['files'] == public['files']
assert public['paired_shard']['g1_soup'] == public['g1_soup'] == a152['g1_soup']
target = repo / f'outputs/handoff/v22/C/v27C-soup-{pair}-plans-r{args.attempt:02d}.json'
assert not target.exists()
report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(), 'verdict': 'GO',
    'scope': 'Raw final checkpoint bindings, identical initialization and exact public/A152 soup transport; live admission still required.',
    'pair': pair, 'parents': binding_pins, 'public_job': job, 'a152_job': a152['job'],
    'public_plan_sha256': sha(public_path / 'plan.local.json'), 'a152_plan_sha256': sha(a152_path / 'plan.local.json'),
    'public_files_rehashed': len(public['files']), 'A152_files_rehashed': len(expanded['files']),
    'coefficients': [0.5, 0.5], 'producer_metrics_read': False, 'script_sha256': sha(Path(__file__))}
atomic_json(target, report)
print(json.dumps({k: report[k] for k in ('verdict', 'pair', 'public_files_rehashed', 'A152_files_rehashed')}))
