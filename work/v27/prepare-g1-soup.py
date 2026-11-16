"""Prepare the already approved same-init uniform soup with unchanged public shards."""
import argparse
import base64
import copy
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

repo = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(repo / 'scripts'), str(repo / 'src')]
from v26a_kaggle import sealed
from v26a_measure import bind_public_inputs, digest
from v26a_training_plan import sha
from v208_prepare_public import seal
from v208_public import fit_receipt
from v208_public_worker import validate_plan
from v27a_final_a152 import prepare as prepare_a152
from v27a_soup import checked_soup, combine
from lifemate.run_io import atomic_json

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('pair', choices=['ab', 'ac', 'dg', 'd-first-final'])
parser.add_argument('--attempt', type=int, default=1)
args = parser.parse_args()
assert args.attempt in (1, 2)
records, plans, specs, pres = [], [], [], []
parents = [('d', 'final'), ('d', 'first')] if args.pair == 'd-first-final' else [(letter, 'final') for letter in args.pair]
for letter, stage in parents:
    job = f'v26a-g1{letter}-{stage}-public-01'
    launch = repo / 'outputs/kaggle' / job / 'launch'
    plan, pre, _ = sealed(launch)
    check_path = repo / f'outputs/handoff/v22/C/v27C-g1{letter}-{stage}-checkpoint.json'
    check = json.loads(check_path.read_text())
    assert check['verdict'] == 'GO' and check['binding'] == plan['g1_checkpoint']
    records.append({'job': job, 'plan_sha256': sha(launch / 'plan.local.json'),
                    'checker': str(check_path.relative_to(repo)), 'checker_sha256': sha(check_path)})
    plans.append(plan)
    pres.append(pre)
    specs.append(pre['checkpoint_spec'])
spec = combine(*specs)
slug = 'g1d-first-final' if args.pair == 'd-first-final' else f'g1{args.pair[0]}-g1{args.pair[1]}'
job = f'v26a-soup-{slug}-public-{args.attempt:02d}'
output = repo / 'outputs/kaggle' / job / 'launch'
aoutput = output.parent.parent / job.replace('-public-', '-a152-') / 'launch'
assert not output.exists() and not aoutput.exists(), 'Preserve sealed soup preparations'
plan = copy.deepcopy(plans[0])
plan.update(job=job, g1_soup={'parents': records})
reference = json.loads(base64.b64decode(plan['files']['reference.json']))
raw = (json.dumps(spec) + '\n').encode()
plan['files']['spec.json'] = base64.b64encode(raw).decode()
plan['pins']['spec.json'] = digest(raw)
reference.update(spec_sha256=digest(raw), fit_receipt=fit_receipt(spec))
raw = (json.dumps(reference) + '\n').encode()
plan['files']['reference.json'] = base64.b64encode(raw).decode()
plan['pins']['reference.json'] = digest(raw)
for name in ('files', 'pins', 'g1_soup'):
    plan['paired_shard'][name] = copy.deepcopy(plan[name])
plan['paired_shard']['job'] = job + '-p1'
bp = json.loads((repo / f'work/v27/final-wave/{args.pair[0]}.json').read_text())
bindings = bind_public_inputs(plan, [repo / n for n in bp['input_manifests']])
validate_plan(plan)
checked_soup(repo, plan)
worker_path = repo / 'outputs/kaggle' / records[0]['job'] / 'launch/input/public-worker.py'
assert sha(worker_path) == pres[0]['worker_sha256']
pre = seal(plan, worker_path.read_bytes(), output)
pre.update(passed=True, panel='public', variant='soup-G1' + args.pair,
    samples=634, flags=plan['v26_flags'], checkpoint_spec=spec,
    g1_checkpoint=plan['g1_checkpoint'], g1_soup=plan['g1_soup'],
    input_bindings=bindings, controller_freeze=pres[0]['controller_freeze'],
    original_plan_sha256=pres[0]['original_plan_sha256'],
    evaluation_labels_uploaded=False, final_states_uploaded=False)
atomic_json(output / 'cpu-preflight.json', pre)
aresult = prepare_a152(repo, output, repo / bp['evaluation_plan'],
    repo / bp['evaluation_asset'], aoutput, bp['matched_parent_job'])
receipt = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
    'status': 'SEALED_AWAIT_SEPARATE_CHECKER', 'pair': args.pair,
    'public_job': job, 'a152_job': aresult['job'], 'parents': records,
    'public_plan_sha256': sha(output / 'plan.local.json'),
    'a152_plan_sha256': sha(aoutput / 'plan.local.json'),
    'method': 'uniform-merged-weights', 'coefficients': [0.5, 0.5],
    'training': False, 'GPU_jobs_started': False, 'script_sha256': sha(Path(__file__))}
atomic_json(repo / f'work/v27/soup-{args.pair}-preparation-r{args.attempt:02d}.json', receipt)
print(json.dumps(receipt))
