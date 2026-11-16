"""Launch only checked B-owned exports after fresh locked inventory admission."""
import argparse
import ast
import copy
import hashlib
import json
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from common import ROOT,HERE,REGISTRY,AUTH,job as jobname
sys.path[:0] = [str(ROOT / p) for p in ('scripts', 'src',
    'outputs/handoff/v22/A/g1/operations-source-v1', 'outputs/kaggle/group-sharing-20261105-01')]
from kaggle_claims import edit_claims, live_admission, observe_remote_status
from kagglesdk.security.types.iam_service import (
    GetIamPolicyRequest,
    SetIamPolicyRequest,
)
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from share_records import metadata, principals
from v25_collect import authenticate

from lifemate.run_io import atomic_json

load = lambda p: json.loads(Path(p).read_text())
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
now = lambda: datetime.now(ZoneInfo('Asia/Ho_Chi_Minh'))


def export_budget(pre, stamp):
    deadline = datetime(2026, 11, 16, 18, tzinfo=ZoneInfo('Asia/Ho_Chi_Minh'))
    if (stamp > datetime(2026,11,16,15,tzinfo=ZoneInfo('Asia/Ho_Chi_Minh')) or pre.get('wall_cap_hours') != 1 or pre.get('physical_gpu_hour_cap') != 2
            or stamp + timedelta(hours=pre['wall_cap_hours']) > deadline):
        raise ValueError('Require the declared T4-pair export cap before model freeze')
    return pre['physical_gpu_hour_cap'], deadline.isoformat()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('job')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--access-only', action='store_true')
    args = parser.parse_args()
    assert not (args.execute and args.access_only)
    job = args.job
    assert job in [jobname(k,'merge') for k in REGISTRY]
    assert job.startswith('v27b-') and job.endswith('-merge-01')
    work = HERE / 'exports' / job
    pre = load(work / 'preflight.json')
    reviews = sorted((ROOT / 'outputs/handoff/v22/C').glob('v27C-' + job + '-plan*.json'))
    matching = [p for p in reviews if load(p).get('preflight_sha256') == sha(work / 'preflight.json')]
    assert matching, 'Require a checker for the current preparation bytes'
    cpath = matching[-1]
    review = load(cpath)
    assert review['verdict'] == 'GO' and review['job'] == job
    for name, key in [('notebook.ipynb', 'notebook_sha256'), ('plan.local.json', 'plan_sha256'),
                      ('source/release.json', 'source_release_sha256'), ('preflight.json', 'preflight_sha256')]:
        assert sha(work / name) == review[key]
    lanes = load(ROOT / 'outputs/handoff/v22/LANES.json')
    account = pre['account']
    assert account in lanes['lanes']['M']['accounts'] and account != 'acc13'
    for transfer in lanes['transfers']:
        if transfer['account'] == account and transfer['from'] == 'M':
            raise ValueError('Check recorded account transfer before reusing this account')
    if not args.execute and not args.access_only:
        print(json.dumps({'job': job, 'account': account, 'local_launch_preconditions': 'PASS', 'GPU_started': False}))
        return
    api = authenticate(ROOT, account)
    with api.build_kaggle_client() as client:
        request = IntrospectTokenRequest()
        request.token = client.api_token
        identity = client.security.oauth_client.introspect_token(request)
        assert identity.active
        owner = identity.username
        dependencies = []
        for kind, refs in [('datasets', pre['datasets']), ('kernels', pre['kernels'])]:
            for ref in refs:
                detail = metadata(client, {'kind': kind, 'ref': ref})
                assert detail['isPrivate']
                if kind == 'kernels':
                    assert detail['currentVersionNumber'] == 1
                dependencies.append({'kind': kind, 'ref': ref, 'private': True})
    atomic_json(work / 'dependency-access.json', {'time': now().isoformat(), 'account': account,
                                               'dependencies': dependencies, 'read_only': True})
    if args.access_only:
        print(json.dumps({'job': job, 'account': account, 'private_dependencies': 'READABLE', 'GPU_started': False}))
        return
    assert shutil.disk_usage(ROOT).free >= 95 * 2**30
    launch = work / 'launch'
    assert not (launch / 'push-attempt.json').exists(), 'Reconcile any earlier push; never retry blindly'
    kernel = launch / 'kernel'
    kernel.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(work / 'notebook.ipynb', kernel / 'notebook.ipynb')
    atomic_json(launch / 'preregistration.json', {'time': now().isoformat(), 'job': job, 'session': 'V27',
        'authorization': AUTH, 'purpose': 'Speculative exact candidate inference-weight export',
        'checker': str(cpath.relative_to(ROOT)), 'checker_sha256': sha(cpath),
        'learn': 'research/lifemate/v27-LEARN.md', 'wall_cap_hours': 1,
        'physical_gpu_hour_cap': 2, 'training': False, 'new_data_upload': False})
    meta = {'id': owner + '/zaic26-' + job, 'title': 'ZAIC26 ' + job, 'code_file': 'notebook.ipynb',
            'language': 'python', 'kernel_type': 'notebook', 'is_private': True,
            'enable_gpu': True, 'enable_internet': True, 'dataset_sources': pre['datasets'],
            'kernel_sources': pre['kernels'], 'competition_sources': []}
    atomic_json(kernel / 'kernel-metadata.json', meta)
    gpu_hours, deadline = export_budget(pre, now())
    claims_path = ROOT / 'outputs/handoff/kaggle-claims.json'
    with edit_claims(claims_path, timeout=30, handoff=str(ROOT / 'outputs/handoff/v22/V27-NOW.md')) as doc:
        assert not any(c['job'] == job for c in doc['claims'])
        observed = live_admission(api, metadata, doc, 'V27', account, gpu_hours,
                                  next_deadline=deadline, new_kernel=meta['id'],
                                  concurrency_path=ROOT / 'outputs/handoff/kaggle-concurrency.json')
        stamp = now()
        claim = {'job': job, 'account': account, 'session': 'V27', 'kernel_slug': meta['id'],
                 'status': 'claimed', 'claimed_at': stamp.isoformat(),
                 'expected_end': (stamp + timedelta(hours=1)).isoformat(), 'gpu_hours_estimate': gpu_hours,
                 'quota_at_claim': observed['gpu_hours_remaining'],
                 'quota_shared': bool(observed['inventory_gpu_jobs']),
                 'concurrent_job_ids': observed['inventory_gpu_jobs'],
                 'authorization': AUTH, 'attempt': 1, 'finish_by': deadline,
                 'evidence_directory': str(work.relative_to(ROOT))}
        doc['claims'].append(claim)
        atomic_json(launch / 'inventory.json', observed)
        atomic_json(launch / 'claim.json', claim)
    atomic_json(launch / 'push-attempt.json', {'time': now().isoformat(), 'notebook_sha256': review['notebook_sha256']})
    result = api.kernels_push(str(kernel), timeout='3600', acc='NvidiaTeslaT4').to_dict()
    atomic_json(launch / 'push-result.json', result)
    assert result.get('versionNumber') == 1
    assert not any(result.get(k) for k in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
    actual = result['ref'].removeprefix('/code/')
    assert actual == meta['id']
    status = str(api.kernels_status(actual).status).split('.')[-1]
    with edit_claims(claims_path, timeout=30, handoff=str(ROOT / 'outputs/handoff/v22/V27-NOW.md')) as doc:
        current = next(c for c in doc['claims'] if c['job'] == job)
        assert current['session'] == 'V27' and current['account'] == account
        current.update(status='running', notebook_version=1, submitted_at=now().isoformat())
        observe_remote_status(current, status, at=now())
    helper = ROOT / '.worktrees/ship/work/v24b/kaggle_common.py'
    node = next(n for n in ast.parse(helper.read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'share')
    namespace = dict(globals(), copy=copy, principals=principals,
                     GetIamPolicyRequest=GetIamPolicyRequest, SetIamPolicyRequest=SetIamPolicyRequest)
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(helper), 'exec'), namespace)  # noqa: S102 -- reviewed local share() only
    namespace['share'](api, owner, 'kernels', actual, launch / 'privacy.json')
    atomic_json(work / 'launched.json', {'time': now().isoformat(), 'job': job, 'account': account,
                                      'status': status, 'private_group_shared': True, 'weights_downloaded': False})
    print(json.dumps({'job': job, 'account': account, 'submitted': True, 'status': status, 'private_group_shared': True}))


if __name__ == '__main__':
    main()
