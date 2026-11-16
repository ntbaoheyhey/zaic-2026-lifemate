"""Launch only the checked G1d/G1g pilot pair through its B-local evidence view."""
import argparse
import ast
import copy
import json
import os
import runpy
import shutil
import sys
from datetime import timedelta
from pathlib import Path

import launch_export as exports
from pilot_pair_contract import installed as soup_installed
from transport import installed as transport_installed
from transport import sealed_b

ROOT, HERE, load, sha, now = exports.ROOT, exports.HERE, exports.load, exports.sha, exports.now
sys.path[:0] = [str(ROOT / p) for p in ('scripts', 'src', 'outputs/handoff/v22/A/g1/operations-source-v1',
                                     'outputs/kaggle/group-sharing-20261105-01')]
from kaggle_claims import edit_claims, live_admission, observe_remote_status
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from share_records import metadata
from v25_collect import authenticate
from v25_launch import read_dataset_file, wait_for_created_input
from v26a_kaggle import current_review, dependencies

from lifemate.run_io import atomic_json

BUS = ROOT / 'outputs/handoff/v22'
JOBS = {panel: 'v27lb-soup-g1d-first-g1g-first-' + panel + '-01' for panel in ('public', 'a152')}
ACCOUNTS = {'public': 'acc18', 'a152': 'acc21'}
VIEW = HERE / 'evidence-view'


def input_slug(job):
    if job not in JOBS.values():
        raise ValueError('Unknown pilot-pair input job')
    panel = next(panel for panel, value in JOBS.items() if value == job)
    return f'zaic26-v27lb-pilot-pair-{panel}-01-input'


def require_window(account, lanes, seconds, finish_by, stamp):
    if account not in lanes['lanes']['B']['accounts'] or account == 'acc13':
        raise ValueError('Only current B accounts are admitted')
    if any(row['account'] == account and row['from'] == 'B' for row in lanes['transfers']):
        raise ValueError('Preserve a recorded account transfer until explicitly reconciled')
    end = exports.datetime.fromisoformat(finish_by)
    if stamp.tzinfo is None or end.tzinfo is None or stamp + timedelta(seconds=seconds) > end:
        raise ValueError('The full run must finish before the scored-candidate deadline')


def local_contract(panel):
    job, account = JOBS[panel], ACCOUNTS[panel]
    origin = VIEW / 'outputs/kaggle' / job / 'launch'
    plan, pre, files = sealed_b(origin)
    review_path = BUS / 'C/v27C-v27lb-pilot-pair-plans-r02.json'
    review = load(review_path)
    key = 'public' if panel == 'public' else 'a152'
    assert review['verdict'] == 'GO' and review['jobs'][key] == job
    assert review[key + '_plan_sha256'] == sha(origin / 'plan.local.json')
    assert review[key + '_preflight_sha256'] == sha(origin / 'cpu-preflight.json')
    assert review['contract_sha256'] == sha(HERE / 'pilot_pair_contract.py')
    assert review['transport_sha256'] == sha(HERE / 'transport.py')
    assert plan['session'] == 'V27LB' and plan['training'] is False
    assert plan['finish_by'] == '2026-11-16T16:00:00+07:00'
    assert plan['hard_wall_seconds'] == (11520 if panel == 'public' else 5400)
    assert pre['estimate_hours'] == plan['hard_wall_seconds'] / 3600
    require_window(account, load(BUS / 'LANES.json'), plan['hard_wall_seconds'], plan['finish_by'], now())
    with transport_installed(), soup_installed():
        current_review(VIEW, plan)
    original = ROOT / load(ROOT / 'work/v27/final-wave/d.json')['original_path']
    original = original.parent
    datasets = load(original / 'kernel-metadata.json')['dataset_sources']
    if panel == 'a152':
        datasets = [ref for ref in datasets if not ref.endswith('-input')]
    claims = load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
    spec = pre['checkpoint_spec']
    kernels = [next(c for c in claims if c['job'] == s['job'])['kernel_slug']
               for s in (spec, spec['soup']['second'])]
    result = {'job': job, 'account': account, 'session': 'V27LB', 'panel': panel,
        'plan_sha256': pre['plan_sha256'], 'notebook_sha256': pre['notebook_sha256'],
        'preflight_sha256': sha(origin / 'cpu-preflight.json'), 'datasets': datasets, 'kernels': kernels,
        'input_sha256': {name: sha(path) for name, path in files.items()},
        'plan_checker': str(review_path.relative_to(ROOT)), 'plan_checker_sha256': sha(review_path),
        'launcher_sha256': sha(Path(__file__)), 'finish_by': plan['finish_by'],
        'estimate_hours': pre['estimate_hours'], 'training': False}
    result['physical_gpu_hour_cap'] = pre['estimate_hours'] * 2
    result['inherited_launcher_sha256'] = sha(HERE / 'launch_measurement.py')
    return plan, pre, files, original, result


def physical_reservations(doc, account):
    conservative = copy.deepcopy(doc)
    for row in conservative['claims']:
        if row.get('account') == account and row.get('status') in {'running', 'claimed', 'pushing'}:
            export = HERE / 'exports' / row['job'] / 'preflight.json'
            measurement = HERE / 'measurements' / row['job'] / 'preflight.json'
            if export.exists():
                cap = load(export)['physical_gpu_hour_cap']
            elif measurement.exists():
                cap = 2 * load(measurement)['estimate_hours']
            else:
                raise ValueError('Unknown active job physical cap; reconcile before admission')
            row['gpu_hours_estimate'] = max(row['gpu_hours_estimate'], cap)
    return conservative


def share(api, owner, kind, ref, path):
    assert ref.startswith(owner + '/zaic26-v27lb-')
    helper = ROOT / '.worktrees/ship/work/v24b/kaggle_common.py'
    node = next(n for n in ast.parse(helper.read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'share')
    namespace = dict(vars(exports))
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(helper), 'exec'), namespace)  # noqa: S102 -- same reviewed share function as B2
    namespace['share'](api, owner, kind, ref, path)


def stage_input(api, owner, plan, files, work):
    launch, stage = work / 'launch', work / 'input'
    stage.mkdir(exist_ok=True)
    for name, source in files.items():
        target = stage / name
        if target.exists():
            assert sha(target) == sha(source)
        else:
            os.link(source, target)
    ref = owner + '/' + input_slug(plan['job'])
    atomic_json(stage / 'dataset-metadata.json', {'id': ref,
        'title': ('ZAIC26 ' + plan['job'] + ' private input')[:50], 'licenses': [{'name': 'other'}]})
    created = launch / 'dataset-create.json'
    if not created.exists():
        assert not (launch / 'dataset-attempt.json').exists(), 'Reconcile earlier create before retry'
        atomic_json(launch / 'dataset-attempt.json', {'time': now().isoformat(), 'ref': ref})
        result = api.dataset_create_new(str(stage), public=False, quiet=True, convert_to_csv=False).to_dict()
        atomic_json(created, result)
        assert not result.get('error')
    observations = wait_for_created_input(api, ref, load(created))
    atomic_json(launch / 'dataset-readiness.json', {'observations': observations})
    share(api, owner, 'datasets', ref, launch / 'sharing-dataset.json')
    for name, source in files.items():
        if name.endswith(('-plan.zlib', '-worker.py')):
            read_dataset_file(api, metadata, ref, name, sha(source), launch / 'input-read')
    return ref


def main(panel, mode):
    plan, pre, files, original, local = local_contract(panel)
    job, account = local['job'], local['account']
    work = HERE / 'measurements' / job / 'attempt02'
    work.mkdir(parents=True, exist_ok=True)
    path = work / 'preflight.json'
    if path.exists():
        assert load(path) == local, 'Preserve changed preparation for diagnosis'
    elif mode == 'plan':
        atomic_json(path, local)
    else:
        raise ValueError('Run local plan and separate check before any network action')
    checked = BUS / 'C' / ('v27C-' + job + '-launch-plan-r02.json')
    if mode == 'plan':
        print(json.dumps({'job': job, 'account': account, 'prepared': True, 'GPU_started': False}))
        return
    if mode == 'check':
        assert not checked.exists()
        atomic_json(checked, {'time': now().isoformat(), 'verdict': 'GO', **local,
            'producer_metrics_read': False, 'preparation_sha256': sha(path),
            'scope': 'Recomputed sealed-plan launch contract only; fresh live admission and access still required.'})
        print(json.dumps({'job': job, 'verdict': 'GO', 'scope': 'local launch contract'}))
        return
    check = load(checked)
    assert check['verdict'] == 'GO' and check['preparation_sha256'] == sha(path)
    assert all(check[key] == value for key, value in local.items())
    launch = work / 'launch'
    launch.mkdir(exist_ok=True)
    assert not (launch / 'push-attempt.json').exists(), 'Reconcile earlier push; never repeat'
    assert shutil.disk_usage(ROOT).free >= 95 * 2**30
    api = authenticate(ROOT, account)
    api.upload_complete = runpy.run_path(str(ROOT / 'work/v23a/chunked-upload.py'))['upload_complete']
    api.MAX_UPLOAD_RESUME_ATTEMPTS = 3
    with api.build_kaggle_client() as client:
        request = IntrospectTokenRequest()
        request.token = client.api_token
        identity = client.security.oauth_client.introspect_token(request)
        assert identity.active
        owner = identity.username
    with transport_installed(), soup_installed():
        datasets, kernels = dependencies(VIEW, api, metadata, plan, pre, launch, original)
    assert datasets == local['datasets'] and kernels == local['kernels']
    if mode == 'access':
        print(json.dumps({'job': job, 'account': account, 'pinned_dependencies': 'READABLE', 'GPU_started': False}))
        return
    dataset = stage_input(api, owner, plan, files, work)
    kernel = launch / 'kernel'
    kernel.mkdir(exist_ok=True)
    notebook = VIEW / 'outputs/kaggle' / job / 'launch/kernel/notebook.ipynb'
    shutil.copyfile(notebook, kernel / 'notebook.ipynb')
    assert sha(kernel / 'notebook.ipynb') == pre['notebook_sha256']
    meta = {'id': owner + '/zaic26-' + job, 'title': 'ZAIC26 ' + job,
        'code_file': 'notebook.ipynb', 'language': 'python', 'kernel_type': 'notebook',
        'is_private': True, 'enable_gpu': True, 'enable_internet': True,
        'dataset_sources': [*datasets, dataset], 'kernel_sources': kernels, 'competition_sources': []}
    atomic_json(kernel / 'kernel-metadata.json', meta)
    atomic_json(launch / 'kernel-ready.json', {'account': account, 'plan_sha256': pre['plan_sha256'],
        'private_pinned_reads_verified': True, 'input_sha256': local['input_sha256']})
    if mode == 'prepare':
        print(json.dumps({'job': job, 'account': account, 'private_staged': True, 'GPU_started': False}))
        return
    require_window(account, load(BUS / 'LANES.json'), plan['hard_wall_seconds'], plan['finish_by'], now())
    with transport_installed(), soup_installed():
        current_review(VIEW, plan)
    with edit_claims(ROOT / 'outputs/handoff/kaggle-claims.json', timeout=30, handoff=str(BUS / 'V27B-NOW.md')) as doc:
        assert not any(c['job'] == job for c in doc['claims'])
        admission_doc = physical_reservations(doc, account)
        observed = live_admission(api, metadata, admission_doc, 'V27LB', account, local['physical_gpu_hour_cap'],
            next_deadline=plan['finish_by'], new_kernel=meta['id'],
            concurrency_path=ROOT / 'outputs/handoff/kaggle-concurrency.json')
        stamp = now()
        claim = {'job': job, 'session': 'V27LB', 'account': account, 'kernel_slug': meta['id'],
            'status': 'claimed', 'claimed_at': stamp.isoformat(),
            'expected_end': (stamp + timedelta(seconds=plan['hard_wall_seconds'])).isoformat(),
            'gpu_hours_estimate': local['physical_gpu_hour_cap'], 'quota_at_claim': observed['gpu_hours_remaining'],
            'quota_shared': bool(observed['inventory_gpu_jobs']), 'concurrent_job_ids': observed['inventory_gpu_jobs'],
            'authorization': 'USER-APPROVED v27.9-B4', 'attempt': 1, 'finish_by': plan['finish_by'],
            'evidence_directory': str(work.relative_to(ROOT))}
        doc['claims'].append(claim)
        atomic_json(launch / 'inventory.json', observed)
        atomic_json(launch / 'claim.json', claim)
    atomic_json(launch / 'push-attempt.json', {'time': now().isoformat(), 'notebook_sha256': pre['notebook_sha256']})
    result = api.kernels_push(str(kernel), timeout=str(plan['hard_wall_seconds']), acc='NvidiaTeslaT4').to_dict()
    atomic_json(launch / 'push-result.json', result)
    assert result.get('versionNumber') == 1
    assert not any(result.get(k) for k in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
    assert result['ref'].removeprefix('/code/') == meta['id']
    status = str(api.kernels_status(meta['id']).status).split('.')[-1]
    with edit_claims(ROOT / 'outputs/handoff/kaggle-claims.json', timeout=30, handoff=str(BUS / 'V27B-NOW.md')) as doc:
        current = next(c for c in doc['claims'] if c['job'] == job)
        assert current['session'] == 'V27LB' and current['account'] == account
        current.update(status='running', notebook_version=1, submitted_at=now().isoformat())
        observe_remote_status(current, status, at=now())
    share(api, owner, 'kernels', meta['id'], launch / 'sharing-kernel.json')
    with api.build_kaggle_client() as client:
        detail = metadata(client, {'kind': 'kernels', 'ref': meta['id']})
    assert detail['isPrivate'] and detail['enableGpu']
    assert set(detail['datasetDataSources']) == set(meta['dataset_sources'])
    assert set(detail['kernelDataSources']) == set(meta['kernel_sources'])
    atomic_json(launch / 'privacy.json', {'private': True, 'group_editor_verified': True, 'attachments_verified': True})
    atomic_json(work / 'launched.json', {'time': now().isoformat(), 'job': job, 'account': account,
        'status': status, 'private_group_shared': True, 'weights_downloaded': False})
    print(json.dumps({'job': job, 'account': account, 'submitted': True, 'status': status}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('panel', choices=['public', 'a152'])
    parser.add_argument('mode', choices=['plan', 'check', 'access', 'prepare', 'push'])
    args = parser.parse_args()
    main(args.panel, args.mode)
