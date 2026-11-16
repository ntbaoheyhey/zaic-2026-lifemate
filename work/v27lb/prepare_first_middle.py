"""Seal the authorized first/c1440 soup with unchanged inference source."""
import base64
import copy
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).parent
sys.path[:0] = [str(ROOT / p) for p in ('scripts', 'src')]
from soup_contract import checked_soup, installed
from transport import installed as transport_installed
from transport import sealed_b
from v26a_kaggle import sealed
from v26a_measure import bind_public_inputs, digest
from v26a_training_plan import load, sha
from v27a_final_a152 import prepare as prepare_a152
from v27a_soup import combine
from v208_prepare_public import seal
from v208_public import fit_receipt
from v208_public_worker import validate_plan

from lifemate.run_io import atomic_json


def main():
    records, plans, pres, specs = [], [], [], []
    for stage in ('c1440', 'first'):
        parent_job = f'v26a-g1d-{stage}-public-01'
        launch = ROOT / 'outputs/kaggle' / parent_job / 'launch'
        parent, pre, _ = sealed(launch)
        review_path = ROOT / f'outputs/handoff/v22/C/v27C-g1d-{stage}-checkpoint.json'
        review = load(review_path)
        assert review['verdict'] == 'GO' and review['binding'] == parent['g1_checkpoint']
        records.append({'job': parent_job, 'plan_sha256': sha(launch / 'plan.local.json'),
                        'checker': str(review_path.relative_to(ROOT)), 'checker_sha256': sha(review_path)})
        plans.append(parent)
        pres.append(pre)
        specs.append(pre['checkpoint_spec'])
    spec = combine(*specs)
    job = 'v27lb-soup-g1d-first-c1440-public-01'
    output = ROOT / 'outputs/kaggle' / job / 'launch'
    aoutput = output.parent.parent / job.replace('-public-', '-a152-') / 'launch'
    assert not aoutput.exists(), 'Preserve an existing A152 preparation'
    plan = copy.deepcopy(plans[0])
    plan.update(job=job, session='V27LB', v27lb_authorization='USER-APPROVED v27.9-B4',
                finish_by='2026-11-16T16:00:00+07:00', g1_soup={'parents': records})
    reference = json.loads(base64.b64decode(plan['files']['reference.json']))
    raw = (json.dumps(spec) + '\n').encode()
    plan['files']['spec.json'] = base64.b64encode(raw).decode()
    plan['pins']['spec.json'] = digest(raw)
    reference.update(spec_sha256=digest(raw), fit_receipt=fit_receipt(spec))
    raw = (json.dumps(reference) + '\n').encode()
    plan['files']['reference.json'] = base64.b64encode(raw).decode()
    plan['pins']['reference.json'] = digest(raw)
    for name in ('files', 'pins', 'g1_soup', 'session', 'authorization', 'v27lb_authorization', 'finish_by'):
        plan['paired_shard'][name] = copy.deepcopy(plan[name])
    plan['paired_shard']['job'] = job + '-p1'
    blueprint = load(ROOT / 'work/v27/final-wave/d.json')
    bindings = bind_public_inputs(plan, [ROOT / p for p in blueprint['input_manifests']])
    validate_plan(plan)
    checked_soup(ROOT, plan)
    worker = ROOT / 'outputs/kaggle' / records[0]['job'] / 'launch/input/public-worker.py'
    assert sha(worker) == pres[0]['worker_sha256']
    if output.exists():
        existing, pre, _ = sealed_b(output)
        assert existing == plan and pre['checkpoint_spec'] == spec
        assert pre['worker_sha256'] == sha(worker) and pre['input_bindings'] == bindings
    else:
        pre = seal(plan, worker.read_bytes(), output)
        pre.update(passed=True, panel='public', variant='soup-G1d-first-c1440', samples=634,
                   flags=plan['v26_flags'], checkpoint_spec=spec, g1_checkpoint=plan['g1_checkpoint'],
                   g1_soup=plan['g1_soup'], input_bindings=bindings,
                   controller_freeze=pres[0]['controller_freeze'],
                   original_plan_sha256=pres[0]['original_plan_sha256'],
                   evaluation_labels_uploaded=False, final_states_uploaded=False)
        atomic_json(output / 'cpu-preflight.json', pre)
    with installed():
        aresult = prepare_a152(ROOT, output, ROOT / blueprint['evaluation_plan'],
            ROOT / blueprint['evaluation_asset'], aoutput, blueprint['matched_parent_job'])
    report = {'time': datetime.now(ZoneInfo('Asia/Ho_Chi_Minh')).isoformat(),
              'status': 'SEALED_AWAIT_SEPARATE_CHECKER', 'public_job': job, 'a152_job': aresult['job'],
              'parents': records, 'public_plan_sha256': sha(output / 'plan.local.json'),
              'a152_plan_sha256': sha(aoutput / 'plan.local.json'),
              'method': 'uniform-merged-weights', 'coefficients': [0.5, 0.5],
              'training': False, 'GPU_jobs_started': False, 'script_sha256': sha(Path(__file__)),
              'host_contract_sha256': sha(HERE / 'soup_contract.py'),
              'learn': 'research/lifemate/v27-LEARN-B.md', 'scoring_deadline': '2026-11-16T17:30:00+07:00'}
    atomic_json(HERE / 'first-middle-preparation.json', report)
    print(json.dumps(report))


if __name__ == '__main__':
    with transport_installed():
        main()
