"""One attempt of a checked W4b parity job with private access and locked admission."""
import json
import shutil
import sys
from datetime import datetime, timedelta
from common import ROOT, HERE, load, sha, write, now
from parity_contract import checked_plan, plan_check_path
from parity_admission import live_admission, budget, FINISH
sys.path[:0] = [str(ROOT / 'work/v27'), str(ROOT / 'outputs/handoff/v22/A/g1/operations-source-v1'),
                str(ROOT / 'outputs/kaggle/group-sharing-20261105-01')]
from c720_sharing_v279 import share
from kaggle_claims import edit_claims, observe_remote_status
from kagglesdk.security.types.oauth_service import IntrospectTokenRequest
from share_records import metadata
from v25_collect import authenticate


def launch(key, name):
    work, dest, receipt, plan, review = checked_plan(key, name)
    account = receipt['account']; bus = ROOT / 'outputs/handoff/v22'
    audit = load(bus / 'C/v27C-v281-parity-host-preparation-r02.json')
    assert audit['verdict'] == 'GO' and audit['separate_checker']
    for filename, pin in audit['source_sha256'].items():
        assert sha(HERE / filename) == pin
    access = load(dest / 'access-checker/access.json')
    assert access['verdict'] == 'GO' and access['separate_checker'] and access['account'] == account
    assert access['plan_checker_sha256'] == sha(plan_check_path(name))
    prepared = load(work / 'source-receipt.json')
    freeze = load(bus / 'D2B.json')['controller_freeze']
    assert freeze['code_frozen'] and freeze['status'] == 'FROZEN' and freeze['C2_verdict'] == 'GO'
    assert freeze['commit'] == prepared['controller_commit']
    assert shutil.disk_usage(ROOT).free >= 80 * 2**30
    budget(now(), plan)
    target = ROOT / 'outputs/kaggle' / name / 'launch'
    assert not target.exists(), 'Preserve any previous staging or push attempt'
    kernel = target / 'kernel'; kernel.mkdir(parents=True)
    shutil.copy2(dest / 'notebook.ipynb', kernel / 'notebook.ipynb')
    shutil.copy2(dest / 'plan.json', target / 'plan.local.json')
    api = authenticate(ROOT, account)
    with api.build_kaggle_client() as client:
        request = IntrospectTokenRequest(); request.token = client.api_token
        identity = client.security.oauth_client.introspect_token(request)
        assert identity.active
        owner = identity.username
        for kind, refs in [('datasets', prepared['datasets']), ('kernels', prepared['kernels'])]:
            for ref in refs:
                detail = metadata(client, {'kind': kind, 'ref': ref})
                assert detail['isPrivate'] and detail['currentVersionNumber'] == 1
    meta = {'id': owner + '/zaic26-' + name, 'title': 'ZAIC26 ' + name,
        'code_file': 'notebook.ipynb', 'language': 'python', 'kernel_type': 'notebook',
        'is_private': True, 'enable_gpu': True, 'enable_internet': True,
        'dataset_sources': prepared['datasets'], 'kernel_sources': prepared['kernels'], 'competition_sources': []}
    write(kernel / 'kernel-metadata.json', meta)
    claims = ROOT / 'outputs/handoff/kaggle-claims.json'
    with edit_claims(claims, timeout=30, handoff=str(bus / 'V27-NOW.md')) as doc:
        assert not any(c['job'] == name for c in doc['claims']), 'No duplicate claim or push'
        evidence = live_admission(api, metadata, doc, 'V27', account, plan, new_kernel=meta['id'])
        stamp = now(); wall_hours = budget(stamp, plan)
        assert 0 <= (stamp - datetime.fromisoformat(evidence['observed_at'])).total_seconds() < 60
        claim = {'job': name, 'session': 'V27', 'account': account, 'kernel_slug': meta['id'],
            'status': 'claimed', 'claimed_at': stamp.isoformat(),
            'expected_end': (stamp + timedelta(seconds=plan['hard_wall_seconds'])).isoformat(),
            'gpu_hours_estimate': wall_hours, 'physical_gpu_hour_cap': plan['physical_gpu_hour_cap'],
            'mode': plan['mode'], 'shard': plan['shard'], 'hard_wall_seconds': plan['hard_wall_seconds'],
            'quota_at_claim': evidence['gpu_hours_remaining'], 'v281_parity': True,
            'quota_shared': bool(evidence['inventory_gpu_jobs']), 'concurrent_job_ids': evidence['inventory_gpu_jobs'],
            'authorization': 'USER-APPROVED v28.1 W4b parity', 'attempt': 1, 'finish_by': FINISH}
        doc['claims'].append(claim)
        write(target / 'inventory.json', evidence); write(target / 'claim.json', claim)
    write(target / 'push-attempt.json', {'time': now().isoformat(), 'notebook_sha256': receipt['notebook_sha256']})
    result = api.kernels_push(str(kernel), timeout=str(plan['hard_wall_seconds']), acc='NvidiaTeslaT4').to_dict()
    write(target / 'push-result.json', result)
    ok = result.get('versionNumber') == 1 and result.get('ref', '').removeprefix('/code/') == meta['id'] and not any(result.get(k) for k in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
    with edit_claims(claims, timeout=30, handoff=str(bus / 'V27-NOW.md')) as doc:
        claim = next(c for c in doc['claims'] if c['job'] == name)
        claim.update(notebook_version=result.get('versionNumber'), push_binding_GO=ok)
        if ok:
            claim.update(status='running', submitted_at=now().isoformat())
    assert ok, 'Diagnose uncertain push; never retry blindly'
    share(api, owner, 'kernels', meta['id'], target / 'privacy.json')
    with api.build_kaggle_client() as client:
        detail = metadata(client, {'kind': 'kernels', 'ref': meta['id']})
    assert detail['isPrivate'] and detail['enableGpu'] and detail['currentVersionNumber'] == 1
    assert set(detail['datasetDataSources']) == set(meta['dataset_sources'])
    assert set(detail['kernelDataSources']) == set(meta['kernel_sources'])
    write(target / 'remote-metadata-v1.json', detail)
    status = str(api.kernels_status(meta['id']).status).split('.')[-1]
    with edit_claims(claims, timeout=30, handoff=str(bus / 'V27-NOW.md')) as doc:
        observe_remote_status(next(c for c in doc['claims'] if c['job'] == name), status, at=now())
    write(dest / 'launched.json', {'time': now().isoformat(), 'job': name, 'account': account,
                                 'status': status, 'private_group_shared': True})
    print(json.dumps({'job': name, 'account': account, 'status': status, 'private_group_shared': True}))


if __name__ == '__main__':
    launch(*sys.argv[1:])
