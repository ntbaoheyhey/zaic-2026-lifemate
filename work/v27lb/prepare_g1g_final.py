"""Materialize B's G1g-final pair only after terminal raw checkpoint GO."""
import argparse
import base64
import hashlib
import json
import subprocess
from contextlib import contextmanager

from measurement_results import evidence_view
from retained_middle import HERE, ROOT, atomic_json, load, sha
from transport import installed as transport_installed
from transport import sealed_b
from v22_assets import expand_assets
from v26a_kaggle import current_review, sealed
from v26a_measure import OVERLAYS
from v26a_public import checkpoint_evidence
from v26a_score import checked_collection
from v27a_final_a152 import checked_public
from v27a_final_a152 import prepare as prepare_a152

JOB = 'v26a-g1g-final-01'
JOBS = {panel: 'v27lb-g1g-final-' + panel + '-01' for panel in ('public', 'a152')}
BLUEPRINT = ROOT / 'work/v27/final-wave/g.json'
CHECKER = ROOT / 'outputs/handoff/v22/C/v27C-g1g-final-checkpoint.json'


def require_training(plan, blueprint, claim):
    if (blueprint.get('arm') != 'G1g' or blueprint.get('training_job') != JOB
            or blueprint.get('expected_sources') != 2600 or plan.get('job') != JOB
            or plan.get('training') is not True or plan.get('mode') != 'continuation'
            or plan['config']['arm_name'] != 'G1d' or plan['config']['arm']['seed'] != 2
            or plan['init_spec']['job'] != 'v22a-f5-seg02-r02'
            or claim.get('job') != JOB or claim.get('account') != 'acc20'
            or claim.get('status') != 'done' or claim.get('last_remote_status') != 'COMPLETE'
            or claim.get('notebook_version') != 1):
        raise ValueError('Require the exact completed G1g seed2 F5-init continuation')


def prerequisites():
    blueprint = load(BLUEPRINT)
    directory = ROOT / 'outputs/kaggle' / JOB
    plan, pre, _ = sealed(directory / 'launch')
    claim = next(row for row in load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims'] if row['job'] == JOB)
    require_training(plan, blueprint, claim)
    review = load(CHECKER)
    assert review['verdict'] == 'GO' and review['sources_seen'] == 2600
    assert review['blueprint_sha256'] == sha(BLUEPRINT)
    assert review['training_plan_sha256'] == pre['plan_sha256'] == blueprint['training_plan_sha256']
    assert review['collection_sha256'] == sha(directory / 'collected/collection.json')
    current_review(ROOT, plan)
    receipt = checked_collection(directory / 'collected', JOB)
    assert receipt['kernel_slug'] == claim['kernel_slug'] and receipt['notebook_version'] == 1
    spec, binding = checkpoint_evidence(plan, directory / 'collected', receipt)
    binding['source_plan_sha256'] = pre['plan_sha256']
    assert binding == review['binding'] and binding['mode'] == 'continuation'
    assert binding['sources_seen'] == 2600
    return blueprint, spec, binding


@contextmanager
def public_seal_scope():
    import v26a_public

    original = v26a_public.seal_public

    def seal_b(plan, worker, output):
        if plan['job'] != JOBS['public'] or output.parent.name != JOBS['public']:
            raise ValueError('Only the exact B G1g-final public job is allowed')
        for part in (plan, plan['paired_shard']):
            part.update(session='V27LB', v27lb_authorization='USER-APPROVED v27.9-B4',
                        finish_by='2026-11-16T16:00:00+07:00')
        return original(plan, worker, output)

    v26a_public.seal_public = seal_b
    try:
        yield
    finally:
        v26a_public.seal_public = original


def paths(view):
    return {panel: view / 'outputs/kaggle' / job / 'launch' for panel, job in JOBS.items()}


def prepare():
    import v26a_public

    blueprint, _, _ = prerequisites()  # Refuse before any output-directory writes.
    view = evidence_view()
    outputs = paths(view)
    assert not any(path.exists() for path in outputs.values()), 'Preserve existing seals'
    with public_seal_scope():
        public = v26a_public.prepare(
            repo=ROOT, source=ROOT / blueprint['source'], training_launch=ROOT / blueprint['training_launch'],
            original_path=ROOT / blueprint['original_path'],
            input_manifests=[ROOT / path for path in blueprint['input_manifests']], output=outputs['public'])
    a152 = prepare_a152(view, outputs['public'], ROOT / blueprint['evaluation_plan'],
                       ROOT / blueprint['evaluation_asset'], outputs['a152'], blueprint['matched_parent_job'])
    target = HERE / 'g1g-final-preparation.json'
    assert not target.exists()
    atomic_json(target, {'jobs': JOBS, 'status': 'SEALED_AWAIT_CHECKER', 'public': public, 'a152': a152,
                        'source_sha256': sha(__file__), 'checkpoint_checker_sha256': sha(CHECKER), 'GPU_started': False})
    print(json.dumps({'jobs': JOBS, 'status': 'SEALED_AWAIT_CHECKER'}))


def check():
    blueprint, raw_spec, binding = prerequisites()
    view = evidence_view()
    outputs = paths(view)
    target = ROOT / 'outputs/handoff/v22/C/v27C-v27lb-g1g-final-plans.json'
    assert not target.exists()
    public, pp, _ = sealed_b(outputs['public'])
    a152, ap, _ = sealed_b(outputs['a152'])
    original = load(ROOT / blueprint['original_path'])
    for plan in (public, a152):
        current_review(view, plan)
        assert plan['session'] == 'V27LB' and plan['training'] is False
        assert plan['finish_by'] == '2026-11-16T16:00:00+07:00'
        assert plan['g1_checkpoint'] == binding
    spec = json.loads(base64.b64decode(public['files']['spec.json'], validate=True))
    assert {k: v for k, v in spec.items() if k != 'controller'} == {
        k: v for k, v in raw_spec.items() if k != 'controller'}
    assert spec == checked_public(view, a152) == pp['checkpoint_spec'] == ap['checkpoint_spec']
    expanded = expand_assets(a152, outputs['a152'].parent / 'shared-assets')
    for name, encoded in public['files'].items():
        raw = base64.b64decode(encoded, validate=True)
        assert hashlib.sha256(raw).hexdigest() == public['pins'][name] == expanded['pins'][name]
        assert raw == base64.b64decode(expanded['files'][name], validate=True)
        if name in OVERLAYS:
            assert raw == subprocess.check_output(['git', 'show', blueprint['controller_commit'] + ':' + name], cwd=ROOT)
        elif name not in {'spec.json', 'reference.json'}:
            assert raw == base64.b64decode(original['files'][name], validate=True)
    for name, encoded in expanded['files'].items():
        assert hashlib.sha256(base64.b64decode(encoded, validate=True)).hexdigest() == expanded['pins'][name]
    for plan in (public, expanded):
        assert not any('scoring' in name or name.startswith('pools/') for name in plan['pins'])
    assert public['v26_flags'] == a152['v26_flags'] == blueprint['requested_flags']
    assert all(spec['controller'][key] is value for key, value in blueprint['requested_flags'].items())
    assert spec['controller']['max_recovery_calls'] == blueprint['max_recovery_calls'] == 3
    assert spec['alpha'] == 1 and public['hard_wall_seconds'] == 11520 and a152['hard_wall_seconds'] == 5400
    assert pp['samples'] == 634 and ap['samples'] == 152
    assert a152['g1_matched_parent_job'] == blueprint['matched_parent_job']
    assert sha(ROOT / blueprint['evaluation_asset']) == blueprint['evaluation_asset_sha256']
    for i, manifest in enumerate(blueprint['input_manifests']):
        shard = public if i == 0 else public['paired_shard']
        assert sha(ROOT / manifest) == shard['input_manifest_sha256']
    report = {'verdict': 'GO', 'jobs': JOBS, 'binding': binding,
              'public_plan_sha256': sha(outputs['public'] / 'plan.local.json'),
              'a152_plan_sha256': sha(outputs['a152'] / 'plan.local.json'),
              'public_preflight_sha256': sha(outputs['public'] / 'cpu-preflight.json'),
              'a152_preflight_sha256': sha(outputs['a152'] / 'cpu-preflight.json'),
              'checkpoint_checker_sha256': sha(CHECKER), 'source_sha256': sha(__file__),
              'transport_sha256': sha(HERE / 'transport.py'), 'producer_metrics_read': False,
              'GPU_started': False, 'scope': 'Exact completed G1g-final public/A152 plans; fresh private access and admission required.'}
    atomic_json(target, report)
    print(json.dumps({'verdict': 'GO', 'jobs': JOBS, 'GPU_started': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('prepare', 'check'))
    with transport_installed():
        {'prepare': prepare, 'check': check}[parser.parse_args().mode]()
