"""Stage the preregistered retained c1440 without rerunning training."""
import argparse
import copy
import json
import sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / 'scripts'), str(root / 'src')]
from lifemate.run_io import atomic_json
from v26a_kaggle import sealed
from v26a_measure import bind_public_inputs
from v26a_public import bind_checkpoint
from v26a_training_plan import sha
from v208_prepare_public import seal
from v27a_final_a152 import prepare as prepare_a152
from v27a_retained import retained_evidence

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('mode', choices=['bind', 'prepare'])
args = parser.parse_args()
stage = root / 'work/v27/retained-g1d-c1440'
stage.mkdir(parents=True, exist_ok=True)
evidence_path = stage / 'evidence.json'
if args.mode == 'bind':
    assert not evidence_path.exists()
    spec, binding = retained_evidence(root, 'v26a-g1d-final-01')
    atomic_json(evidence_path, {'time': datetime.now().astimezone().isoformat(),
        'selection': 'c1440 closest retained checkpoint to midpoint of c360 and c2600; preregistered before its evaluation',
        'spec': spec, 'binding': binding, 'new_training': False,
        'public_content_used_for_selection': False, 'weights_downloaded': False})
    print(json.dumps({'sources_seen': 1440, 'status': 'BOUND_AWAIT_RAW_CHECKER'}))
    raise SystemExit(0)
evidence = json.loads(evidence_path.read_text())
check_path = root / 'outputs/handoff/v22/C/v27C-g1d-c1440-checkpoint.json'
check = json.loads(check_path.read_text())
assert check['verdict'] == 'GO' and check['evidence_sha256'] == sha(evidence_path)
public_parent = root / 'outputs/kaggle/v26a-g1d-final-public-01/launch'
parent, parent_pre, _ = sealed(public_parent)
job = 'v26a-g1d-c1440-public-01'
output = root / 'outputs/kaggle' / job / 'launch'
aoutput = root / 'outputs/kaggle/v26a-g1d-c1440-a152-01/launch'
assert not output.exists() and not aoutput.exists()
plan = copy.deepcopy(parent)
plan['job'] = job
plan['paired_shard']['job'] = job + '-p1'
plan, spec = bind_checkpoint(plan, evidence['spec'], evidence['binding'],
    parent['g1_review'], parent['v26_flags'], 3)
bp = json.loads((root / 'work/v27/final-wave/d.json').read_text())
bindings = bind_public_inputs(plan, [root / p for p in bp['input_manifests']])
worker = public_parent / 'input/public-worker.py'
assert sha(worker) == parent_pre['worker_sha256']
pre = seal(plan, worker.read_bytes(), output)
pre.update(passed=True, panel='public', variant='G1d-c1440', samples=634,
    flags=plan['v26_flags'], checkpoint_spec=spec, g1_checkpoint=plan['g1_checkpoint'],
    input_bindings=bindings, controller_freeze=parent_pre['controller_freeze'],
    original_plan_sha256=parent_pre['original_plan_sha256'],
    evaluation_labels_uploaded=False, final_states_uploaded=False)
atomic_json(output / 'cpu-preflight.json', pre)
prepare_a152(root, output, root / bp['evaluation_plan'], root / bp['evaluation_asset'],
             aoutput, bp['matched_parent_job'])
atomic_json(stage / 'preparation.json', {'time': datetime.now().astimezone().isoformat(),
    'public_job': job, 'a152_job': aoutput.parent.name,
    'public_plan_sha256': sha(output / 'plan.local.json'),
    'a152_plan_sha256': sha(aoutput / 'plan.local.json'),
    'checkpoint_checker_sha256': sha(check_path), 'status': 'SEALED_AWAIT_TRANSPORT_CHECKER'})
print(json.dumps({'public_job': job, 'a152_job': aoutput.parent.name, 'status': 'SEALED_AWAIT_TRANSPORT_CHECKER'}))
