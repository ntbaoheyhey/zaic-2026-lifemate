"""Seal or independently check the B-local G1d/G1g pilot-pair measurements."""
import argparse
import base64
import copy
import hashlib
import json
import subprocess

from measurement_results import HERE, ROOT, evidence_view
from pilot_pair_contract import PARENTS, PREFIX, checked_soup, installed, require_pair
from transport import installed as transport_installed
from transport import sealed_b
from v22_assets import expand_assets
from v26a_kaggle import current_review, sealed
from v26a_measure import OVERLAYS, bind_public_inputs, digest
from v26a_public import checkpoint_evidence, passed_pilot_checkpoint
from v26a_score import checked_collection, score
from v26a_training_plan import load, sha
from v27a_final_a152 import checked_public
from v27a_final_a152 import prepare as prepare_a152
from v27a_soup import combine
from v208_prepare_public import seal
from v208_public import fit_receipt
from v208_public_worker import validate_plan

from lifemate.run_io import atomic_json

CHECKERS = ('v27C-g1d-first-checkpoint.json', 'v27C-v27lb-g1g-first-checkpoint.json')
JOBS = {panel: PREFIX + panel + '-01' for panel in ('public', 'a152')}


def paths():
    view = evidence_view()
    return view, {panel: view / 'outputs/kaggle' / job / 'launch' for panel, job in JOBS.items()}


def prepare():
    view, output = paths()
    assert all(not path.exists() for path in output.values()), 'Preserve existing preparations'
    records, parents, pres = [], [], []
    for job, checker in zip(PARENTS, CHECKERS, strict=True):
        launch = ROOT / 'outputs/kaggle' / job / 'launch'
        parent, pre, _ = sealed(launch)
        receipt = ROOT / 'outputs/handoff/v22/C' / checker
        assert load(receipt)['verdict'] == 'GO' and load(receipt)['binding'] == parent['g1_checkpoint']
        records.append({'job': job, 'plan_sha256': sha(launch / 'plan.local.json'),
                        'checker': str(receipt.relative_to(ROOT)), 'checker_sha256': sha(receipt)})
        parents.append(parent)
        pres.append(pre)
    spec = combine(*(pre['checkpoint_spec'] for pre in pres))
    plan = copy.deepcopy(parents[0])
    plan.update(job=JOBS['public'], session='V27LB', v27lb_authorization='USER-APPROVED v27.9-B4',
                finish_by='2026-11-16T16:00:00+07:00', g1_soup={'parents': records})
    reference = json.loads(base64.b64decode(plan['files']['reference.json']))
    spec_bytes = (json.dumps(spec) + '\n').encode()
    reference.update(spec_sha256=digest(spec_bytes), fit_receipt=fit_receipt(spec))
    for name, data in [('spec.json', spec_bytes), ('reference.json', (json.dumps(reference) + '\n').encode())]:
        plan['files'][name] = base64.b64encode(data).decode()
        plan['pins'][name] = digest(data)
    for key in ('files', 'pins', 'g1_soup', 'session', 'authorization', 'v27lb_authorization', 'finish_by'):
        plan['paired_shard'][key] = copy.deepcopy(plan[key])
    plan['paired_shard']['job'] = JOBS['public'] + '-p1'
    blueprint = load(ROOT / 'work/v27/final-wave/d.json')
    bindings = bind_public_inputs(plan, [ROOT / p for p in blueprint['input_manifests']])
    validate_plan(plan)
    checked_soup(view, plan)
    worker = ROOT / 'outputs/kaggle' / PARENTS[0] / 'launch/input/public-worker.py'
    assert sha(worker) == pres[0]['worker_sha256']
    pre = seal(plan, worker.read_bytes(), output['public'])
    pre.update(passed=True, panel='public', variant='soup-G1d-first-G1g-first', samples=634,
        flags=plan['v26_flags'], checkpoint_spec=spec, g1_checkpoint=plan['g1_checkpoint'],
        g1_soup=plan['g1_soup'], input_bindings=bindings, controller_freeze=pres[0]['controller_freeze'],
        original_plan_sha256=pres[0]['original_plan_sha256'], evaluation_labels_uploaded=False, final_states_uploaded=False)
    atomic_json(output['public'] / 'cpu-preflight.json', pre)
    prepare_a152(view, output['public'], ROOT / blueprint['evaluation_plan'],
                 ROOT / blueprint['evaluation_asset'], output['a152'], blueprint['matched_parent_job'])
    atomic_json(HERE / 'pilot-pair-preparation.json', {'jobs': JOBS, 'status': 'SEALED_AWAIT_CHECKER',
        'public_plan_sha256': sha(output['public'] / 'plan.local.json'),
        'a152_plan_sha256': sha(output['a152'] / 'plan.local.json'),
        'source_sha256': sha(__file__), 'contract_sha256': sha(HERE / 'pilot_pair_contract.py'),
        'GPU_started': False})
    print(json.dumps({'jobs': JOBS, 'status': 'SEALED_AWAIT_CHECKER', 'GPU_started': False}))


def check(attempt):
    view, output = paths()
    stage = HERE / f'checker/pilot-pair-plans-r{attempt:02d}'
    target = ROOT / f'outputs/handoff/v22/C/v27C-v27lb-pilot-pair-plans-r{attempt:02d}.json'
    assert not stage.exists() and not target.exists()
    stage.mkdir(parents=True)
    public, pp, _ = sealed_b(output['public'])
    a152, ap, _ = sealed_b(output['a152'])
    specs, bindings, inits, seeds, score_pins = [], [], [], [], []
    from measure_public import raw

    for index, job in enumerate(PARENTS):
        parent, _, _ = sealed(ROOT / 'outputs/kaggle' / job / 'launch')
        binding = parent['g1_checkpoint']
        source = ROOT / 'outputs/kaggle' / binding['job']
        training, _, _ = sealed(source / 'launch')
        parent_score, child_score = stage / f'parent-{index}.json', stage / f'child-{index}.json'
        score(ROOT, binding['pilot_gate']['parent_job'], raw.data, ROOT / 'work/v27/checker/evaluation', parent_score)
        score(ROOT, binding['job'], raw.data, ROOT / 'work/v27/checker/evaluation', child_score, parent_score=parent_score)
        gate = passed_pilot_checkpoint(ROOT, training, child_score, parent_score)
        spec, derived = checkpoint_evidence(training, source / 'collected',
            checked_collection(source / 'collected', binding['job']), verified_gate=gate)
        assert all(binding[key] == value for key, value in derived.items())
        spec['controller'] = json.loads(base64.b64decode(parent['files']['spec.json']))['controller']
        specs.append(spec)
        bindings.append(binding)
        inits.append(training['init_spec'])
        seeds.append(training['config']['arm']['seed'])
        score_pins.append({'parent_sha256': sha(parent_score), 'pilot_sha256': sha(child_score), 'gate': gate})
    require_pair(bindings, inits, seeds)
    expected = copy.deepcopy(specs[0])
    expected['soup'] = {'method': 'uniform-merged-weights', 'coefficients': [0.5, 0.5], 'second': specs[1]}
    assert expected == pp['checkpoint_spec'] == ap['checkpoint_spec']
    assert public['g1_checkpoint'] == a152['g1_checkpoint'] == bindings[0]
    assert checked_public(view, a152) == expected
    expanded = expand_assets(a152, output['a152'].parent / 'shared-assets')
    for plan in (public, a152):
        current_review(view, plan)
    for plan in (public, expanded):
        assert plan['session'] == 'V27LB' and not plan['training']
        assert plan['finish_by'] == '2026-11-16T16:00:00+07:00'
        assert not any('scoring' in n or n.startswith('pools/') for n in plan['pins'])
        for name, encoded in plan['files'].items():
            assert hashlib.sha256(base64.b64decode(encoded, validate=True)).hexdigest() == plan['pins'][name]
    for name in OVERLAYS:
        assert base64.b64decode(public['files'][name]) == subprocess.check_output(['git', 'show', '453ae9f1:' + name], cwd=ROOT)
    assert public['paired_shard']['files'] == public['files']
    assert public['paired_shard']['g1_soup'] == public['g1_soup'] == a152['g1_soup']
    assert public['hard_wall_seconds'] == 11520 and a152['hard_wall_seconds'] == 5400
    record = {'verdict': 'GO', 'jobs': JOBS, 'raw_bindings': bindings, 'raw_pilot_scores': score_pins,
        'public_plan_sha256': sha(output['public'] / 'plan.local.json'), 'a152_plan_sha256': sha(output['a152'] / 'plan.local.json'),
        'public_preflight_sha256': sha(output['public'] / 'cpu-preflight.json'), 'a152_preflight_sha256': sha(output['a152'] / 'cpu-preflight.json'),
        'contract_sha256': sha(HERE / 'pilot_pair_contract.py'), 'transport_sha256': sha(HERE / 'transport.py'),
        'source_sha256': sha(__file__), 'producer_metrics_read': False, 'GPU_started': False,
        'scope': 'Raw pilot lineage and exact uniform public/A152 plans; private access and fresh GPU admission still required.'}
    atomic_json(target, record)
    print(json.dumps({'verdict': 'GO', 'jobs': JOBS, 'GPU_started': False}))


def resume_a152():
    view, output = paths()
    assert output['public'].is_dir() and not output['a152'].exists()
    assert not (HERE / 'pilot-pair-preparation.json').exists()
    public, pre, _ = sealed_b(output['public'])
    public_hashes = {str(p.relative_to(output['public'])): sha(p)
                     for p in output['public'].rglob('*') if p.is_file()}
    current_review(view, public)
    checked_soup(view, public)
    blueprint = load(ROOT / 'work/v27/final-wave/d.json')
    prepare_a152(view, output['public'], ROOT / blueprint['evaluation_plan'],
                 ROOT / blueprint['evaluation_asset'], output['a152'], blueprint['matched_parent_job'])
    assert public_hashes == {str(p.relative_to(output['public'])): sha(p)
                             for p in output['public'].rglob('*') if p.is_file()}
    atomic_json(HERE / 'pilot-pair-preparation.json', {'jobs': JOBS, 'status': 'SEALED_AWAIT_CHECKER',
        'public_plan_sha256': pre['plan_sha256'], 'public_preserved': public_hashes,
        'a152_plan_sha256': sha(output['a152'] / 'plan.local.json'),
        'source_sha256': sha(__file__), 'contract_sha256': sha(HERE / 'pilot_pair_contract.py'),
        'resumed_missing_a152_only': True, 'GPU_started': False})
    print(json.dumps({'jobs': JOBS, 'status': 'SEALED_AWAIT_CHECKER', 'public_unchanged': True}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['prepare', 'check', 'resume-a152'])
    parser.add_argument('--attempt', type=int, default=1)
    args = parser.parse_args()
    with transport_installed(), installed():
        if args.mode == 'check':
            check(args.attempt)
        else:
            {'prepare': prepare, 'resume-a152': resume_a152}[args.mode]()
