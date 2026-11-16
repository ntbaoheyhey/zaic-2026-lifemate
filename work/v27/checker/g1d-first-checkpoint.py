"""Recompute the retained G1d pilot gate and first-checkpoint binding from raw files."""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from v26a_kaggle import sealed, current_review
from v26a_public import checkpoint_evidence, passed_pilot_checkpoint
from v26a_score import checked_collection, score
from v26a_training_plan import sha
from lifemate.run_io import atomic_json

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--attempt', type=int, default=1)
args = parser.parse_args()
assert args.attempt >= 1
public_job = 'v26a-g1d-first-public-01'
public, _, _ = sealed(root / 'outputs/kaggle' / public_job / 'launch')
current_review(root, public)
job = public['g1_checkpoint']['job']
directory = root / 'outputs/kaggle' / job
training, pre, _ = sealed(directory / 'launch')
current_review(root, training)
assert training['mode'] == 'pilot' and training['config']['arm_name'] == 'G1d'
raw = directory / 'collected'
collection = checked_collection(raw, job)
suffix = '' if args.attempt == 1 else f'-r{args.attempt:02d}'
dest = root / ('work/v27/checker/g1d-first-checkpoint' + suffix)
dest.mkdir(parents=True, exist_ok=True)
data = Path.home() / 'Downloads/train+public_test'
evaluation = root / 'work/v27/checker/evaluation'
parent = dest / 'parent-raw.json'
child = dest / 'pilot-raw.json'
score(root, 'v26a-f5-date-a152-01', data, evaluation, parent)
score(root, job, data, evaluation, child, parent_score=parent)
gate = passed_pilot_checkpoint(root, training, child, parent)
raw_spec, binding = checkpoint_evidence(training, raw, collection, verified_gate=gate)
expected = public['g1_checkpoint']
assert all(expected[k] == value for k, value in binding.items())
binding['source_plan_sha256'] = pre['plan_sha256']
for key, path in [('pilot_score_sha256', root / 'outputs/handoff/v22/A/g1/g1d-pilot03-a152-score.json'),
                  ('parent_score_sha256', root / 'outputs/handoff/v22/A/g1/f5-date-a152-score.json')]:
    assert sha(path) == expected[key]
    binding[key] = sha(path)
assert binding == expected
assert training['init_spec']['job'] == 'v22a-f5-seg02-r02'
target = root / 'outputs/handoff/v22/C/v27C-g1d-first-checkpoint.json'
assert not target.exists()
report = {'time': datetime.now().astimezone().isoformat(), 'verdict': 'GO',
    'job': job, 'arm': 'G1d', 'binding': binding, 'sources_seen': 360,
    'training_plan_sha256': pre['plan_sha256'], 'collection_sha256': sha(raw / 'collection.json'),
    'adapter_sha256': raw_spec['adapter_sha256'],
    'raw_pilot_score_sha256': sha(child), 'raw_parent_score_sha256': sha(parent),
    'raw_pilot_score': str(child.relative_to(root)), 'raw_parent_score': str(parent.relative_to(root)),
    'raw_gate': gate, 'producer_metrics_read': False,
    'scope': 'Raw retained first checkpoint and pilot gate; exact public source/flags unchanged.'}
atomic_json(target, report)
print(json.dumps({'job': job, 'verdict': 'GO', 'sources_seen': 360, 'pilot_delta': gate['value'] - gate['parent_value']}))
