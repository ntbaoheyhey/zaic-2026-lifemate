import base64
import copy
import hashlib
import json
import sys
from pathlib import Path

sys.path[:0] = ['scripts', 'src']
from v208_lr_pilot import AUTHORIZATION, recipe
from v208_prepare import seal

root = Path('.')
job = root / 'kaggle/jobs/v20-i13-lr-b-01'
parent_path = root / 'kaggle/jobs/v20-g1-b-02/plan.local.json'
parent = json.loads(parent_path.read_text())
contract = json.loads(Path('work/v208-i13-lr/prefix-contract.json').read_text())
sha = lambda data: hashlib.sha256(data).hexdigest()
assert sha(parent_path.read_bytes()) == contract['parent_plan_sha256']
original = {name: base64.b64decode(value) for name, value in parent['files'].items()}
assert sha(original['bundle/messages.jsonl']) == contract['messages_sha256']
messages = [json.loads(line) for line in original['bundle/messages.jsonl'].splitlines()]
by_id = {r['id']: r for r in messages}
selected = [by_id[sid] for sid in contract['ordered_source_ids']]
steps = [json.loads(line) for line in Path('outputs/kaggle/v20-g1-b-02/collected/fit/steps.jsonl').read_text().splitlines()]
assert [r['source'] for r in steps[:1600]] == [r['id'] for r in selected]
config = json.loads(original['bundle/config.json'])
config.update(job=job.name, authorization=AUTHORIZATION, initiative='I13',
              fit_arm='I13-LR', variant='I13', learning_rate=5e-5,
              hard_wall_seconds=14400, parent_source_ids=config['source_ids'],
              source_ids=[r['id'] for r in selected])
config.pop('epoch_one_gate', None)
config['baseline_parent_job'] = 'v20-g1-b-02'
config['baseline_plan_sha256'] = contract['parent_plan_sha256']
config['pilot_gate'] = {'sources': 1600, 'tail_sources': 200,
    'loss_maximum': contract['baseline_last200_loss'] / 2,
    'h50_minimum': 50, 'execution_errors_maximum': 0, 'scoring': 'local-only'}
checked_recipe = recipe(config, selected)
assert checked_recipe['schedule_total_updates'] == 9801
files = {name: Path(name).read_bytes() for name in original
         if name.startswith(('scripts/', 'src/'))}
for module in ('v208_lr_pilot', 'v208_cache_probe', 'v208_merge_probe', 'v208_fit'):
    name = 'scripts/' + module + '.py'
    files[name] = Path(name).read_bytes()
files['bundle/config.json'] = json.dumps(config).encode()
files['bundle/messages.jsonl'] = b''.join(json.dumps(r).encode() + b'\n' for r in selected)
g0 = json.loads(Path('kaggle/jobs/v20-g0-b-03/plan.local.json').read_text())
eval_files = {k: base64.b64decode(v) for k, v in g0['files'].items()
              if k.startswith('bundle/evaluation/')}
eval_config = json.loads(eval_files['bundle/evaluation/config.json'])
h50 = eval_config['panels']['h50']
assert len(h50) == len(set(h50)) == 50
assert set(h50) <= set(config['excluded_ancestry'])
eval_config['panels'] = {'h50': h50}
eval_config['initial_state_hashes'] = {sid: eval_config['initial_state_hashes'][sid] for sid in h50}
for name, data in eval_files.items():
    if '/train_environment/' in name and name.split('/train_environment/')[1].split('/')[0] not in h50:
        continue
    if name == 'bundle/evaluation/data/train/train.jsonl':
        indexed = {r['id']: r for r in map(json.loads, data.splitlines())}
        assert all(set(indexed[sid]) <= {'id', 'context', 'history', 'audio_text', 'audio_path', 'audio'} for sid in h50)
        visible = [{k: v for k, v in indexed[sid].items()
                    if k in {'id', 'context', 'history', 'audio_text'}} for sid in h50]
        data = b''.join(json.dumps(r).encode() + b'\n' for r in visible)
    if name == 'bundle/evaluation/config.json':
        data = json.dumps(eval_config).encode()
    files[name] = data
assert not any('public_test' in name or name.startswith(('g1-evaluation/', 'asr/'))
               or name == 'bundle/asr-manifest.json' for name in files)
plan = {k: copy.deepcopy(parent[k]) for k in ('model', 'template_sha256', 'packages')}
plan.update(job=job.name, phase='G0', initiative='I13', hard_wall_seconds=14400,
            training_seconds=11800,
            files={k: base64.b64encode(v).decode() for k, v in files.items()},
            pins={k: sha(v) for k, v in files.items()})
report = seal(plan, Path('scripts/v20_g0_worker.py').read_bytes(), job, embedded=False)
print(json.dumps(report))
