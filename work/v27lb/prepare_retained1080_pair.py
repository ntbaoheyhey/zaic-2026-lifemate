"""Seal and independently check the c1080 public/A152 pair in the B view."""
import argparse
import base64
import copy
import json
import subprocess

from measurement_results import evidence_view
from retained1080_plan_contract import JOBS, installed, require_public
from retained_middle import HERE, ROOT, atomic_json, evidence, load, sha
from transport import installed as transport_installed
from transport import sealed_b
from v22_assets import expand_assets
from v26a_kaggle import current_review, sealed
from v26a_measure import OVERLAYS, bind_public_inputs, digest
from v26a_public import bind_checkpoint
from v27a_final_a152 import prepare as prepare_a152
from v208_prepare_public import seal
from v208_public import fit_receipt

CHECKER = ROOT / 'outputs/handoff/v22/C/v27C-v27lb-g1d-c1080-checkpoint.json'


def paths():
    view = evidence_view()
    return view, {panel: view / 'outputs/kaggle' / job / 'launch' for panel, job in JOBS.items()}


def prepare():
    view, outputs = paths()
    assert not any(path.exists() for path in outputs.values())
    checked = load(CHECKER)
    assert checked['verdict'] == 'GO'
    source = ROOT / 'outputs/kaggle/v26a-g1d-final-public-01/launch'
    parent, parent_pre, _ = sealed(source)
    spec, binding = evidence(ROOT, 1080)
    assert spec == checked['spec'] and binding == checked['binding']
    plan = copy.deepcopy(parent)
    plan['job'] = JOBS['public']
    plan['paired_shard']['job'] = JOBS['public'] + '-p1'
    plan, spec = bind_checkpoint(plan, spec, binding, parent['g1_review'], parent['v26_flags'], 3)
    for part in (plan, plan['paired_shard']):
        part.update(session='V27LB', v27lb_authorization='USER-APPROVED v27.9-B4',
                    finish_by='2026-11-16T16:00:00+07:00')
    require_public(plan)
    blueprint = load(ROOT / 'work/v27/final-wave/d.json')
    bindings = bind_public_inputs(plan, [ROOT / p for p in blueprint['input_manifests']])
    worker = source / 'input/public-worker.py'
    assert sha(worker) == parent_pre['worker_sha256']
    pre = seal(plan, worker.read_bytes(), outputs['public'])
    pre.update(passed=True, panel='public', variant='G1d-c1080', samples=634,
               flags=plan['v26_flags'], checkpoint_spec=spec, g1_checkpoint=binding,
               input_bindings=bindings, controller_freeze=parent_pre['controller_freeze'],
               original_plan_sha256=parent_pre['original_plan_sha256'],
               evaluation_labels_uploaded=False, final_states_uploaded=False)
    atomic_json(outputs['public'] / 'cpu-preflight.json', pre)
    prepare_a152(view, outputs['public'], ROOT / blueprint['evaluation_plan'],
                 ROOT / blueprint['evaluation_asset'], outputs['a152'], blueprint['matched_parent_job'])
    atomic_json(HERE / 'retained/c00001080/preparation.json', {
        'jobs': JOBS, 'status': 'SEALED_AWAIT_CHECKER', 'checkpoint_checker_sha256': sha(CHECKER),
        'source_sha256': sha(__file__), 'GPU_started': False})
    print(json.dumps({'jobs': JOBS, 'status': 'SEALED_AWAIT_CHECKER'}))


def check():
    view, outputs = paths()
    target = ROOT / 'outputs/handoff/v22/C/v27C-v27lb-g1d-c1080-plans.json'
    assert not target.exists()
    public, pp, _ = sealed_b(outputs['public'])
    a152, ap, _ = sealed_b(outputs['a152'])
    require_public(public)
    raw_spec, binding = evidence(ROOT, 1080)
    raw_check = load(CHECKER)
    assert raw_check['verdict'] == 'GO' and raw_check['spec'] == raw_spec and raw_check['binding'] == binding
    parent, parent_pre, _ = sealed(ROOT / 'outputs/kaggle/v26a-g1d-final-public-01/launch')
    parent_spec = json.loads(base64.b64decode(parent['files']['spec.json']))
    raw_spec['controller'] = parent_spec['controller']
    assert raw_spec['controller']['recover_empty_search'] is True
    assert raw_spec['controller']['date_table'] is True
    assert raw_spec['controller']['untranslated_fallback'] is False
    assert raw_spec['controller']['max_recovery_calls'] == 3
    assert raw_spec == pp['checkpoint_spec'] == ap['checkpoint_spec']
    assert public['g1_checkpoint'] == a152['g1_checkpoint'] == binding
    assert pp['worker_sha256'] == parent_pre['worker_sha256']
    expanded = expand_assets(a152, outputs['a152'].parent / 'shared-assets')
    for plan in (public, a152):
        current_review(view, plan)
        assert plan['session'] == 'V27LB' and not plan['training']
        assert plan['finish_by'] == '2026-11-16T16:00:00+07:00'
    for plan in (public, expanded):
        assert not any('scoring' in name or name.startswith('pools/') for name in plan['pins'])
        for name, value in plan['files'].items():
            assert digest(base64.b64decode(value, validate=True)) == plan['pins'][name]
    for name, value in parent['files'].items():
        if name not in {'spec.json', 'reference.json'}:
            assert public['files'][name] == value
    for name in OVERLAYS:
        assert base64.b64decode(public['files'][name]) == subprocess.check_output(['git', 'show', '453ae9f1:' + name], cwd=ROOT)
    assert public['paired_shard']['files'] == public['files']
    assert public['paired_shard']['g1_checkpoint'] == binding
    ref = json.loads(base64.b64decode(public['files']['reference.json']))
    assert ref['spec_sha256'] == public['pins']['spec.json'] and ref['fit_receipt'] == fit_receipt(raw_spec)
    assert public['hard_wall_seconds'] == 11520 and a152['hard_wall_seconds'] == 5400
    report = {'verdict': 'GO', 'jobs': JOBS, 'raw_binding': binding,
              'public_plan_sha256': sha(outputs['public'] / 'plan.local.json'),
              'a152_plan_sha256': sha(outputs['a152'] / 'plan.local.json'),
              'public_preflight_sha256': sha(outputs['public'] / 'cpu-preflight.json'),
              'a152_preflight_sha256': sha(outputs['a152'] / 'cpu-preflight.json'),
              'checkpoint_checker_sha256': sha(CHECKER), 'source_sha256': sha(__file__),
              'contract_sha256': sha(HERE / 'retained1080_plan_contract.py'),
              'transport_sha256': sha(HERE / 'transport.py'),
              'producer_metrics_read': False, 'GPU_started': False,
              'scope': 'Exact retained c1080 and sealed inference plans only; fresh private access and admission required.'}
    atomic_json(target, report)
    print(json.dumps({'verdict': 'GO', 'jobs': JOBS, 'GPU_started': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('prepare', 'check'))
    with transport_installed(), installed():
        {'prepare': prepare, 'check': check}[parser.parse_args().mode]()
