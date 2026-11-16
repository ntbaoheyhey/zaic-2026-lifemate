"""Independently verify one actual W4b push, live admission and private inputs."""
import json
import sys
from datetime import datetime, timedelta
from common import ROOT, load, sha, write, now
from parity_contract import checked_plan, plan_check_path
from parity_admission import FINISH, LATEST_START, caps


def check(key, name):
    work, dest, receipt, plan, review = checked_plan(key, name)
    wall, physical = caps(plan['mode'], plan['shard'])
    prepared = load(work / 'source-receipt.json')
    launch = ROOT / 'outputs/kaggle' / name / 'launch'
    assert sha(launch / 'plan.local.json') == review['plan_sha256']
    assert sha(launch / 'kernel/notebook.ipynb') == review['notebook_sha256']
    meta, push, attempt, remote, privacy, inv, prereg = [load(launch / n) for n in (
        'kernel/kernel-metadata.json', 'push-result.json', 'push-attempt.json',
        'remote-metadata-v1.json', 'privacy.json', 'inventory.json', 'claim.json')]
    claims = load(ROOT / 'outputs/handoff/kaggle-claims.json')['claims']
    claim = next(c for c in claims if c['job'] == name)
    assert claim['account'] == prereg['account'] == receipt['account']
    assert claim['session'] == prereg['session'] == 'V27' and claim['attempt'] == 1 and claim['v281_parity']
    assert claim['notebook_version'] == push['versionNumber'] == remote['currentVersionNumber'] == 1
    assert claim['push_binding_GO'] and push['ref'].removeprefix('/code/') == meta['id'] == claim['kernel_slug']
    assert not any(push.get(k) for k in ('error', 'invalidDatasetSources', 'invalidKernelSources'))
    assert privacy['private'] and privacy['group_editor_verified'] and remote['isPrivate']
    assert remote['enableGpu'] and meta['enable_gpu'] and meta['is_private']
    assert set(remote['datasetDataSources']) == set(meta['dataset_sources']) == set(prepared['datasets'])
    assert set(remote['kernelDataSources']) == set(meta['kernel_sources']) == set(prepared['kernels'])
    active = [c for c in claims if c['job'] in inv['inventory_gpu_jobs']]
    assert len(active) == len(inv['inventory_gpu_jobs']) <= 1
    assert all(c['account'] == receipt['account'] and c['session'] == 'V27' and c['v281_parity'] for c in active)
    reserved = sum(c['physical_gpu_hour_cap'] for c in active)
    assert inv['existing_full_physical_caps_reserved'] == reserved
    assert inv['physical_gpu_hours_required_with_reserve'] == reserved + physical + 1
    assert inv['gpu_hours_remaining'] >= reserved + physical + 1
    if active:
        assert inv['gpu_batch_concurrent'] == 2
    else:
        assert inv['inventory_idle']
    assert plan['physical_gpu_hour_cap'] == claim['physical_gpu_hour_cap'] == physical
    assert plan['hard_wall_seconds'] == claim['hard_wall_seconds'] == wall and claim['gpu_hours_estimate'] == wall / 3600
    assert (claim['mode'],claim['shard']) == (plan['mode'],plan['shard'])
    observed, attempted = datetime.fromisoformat(inv['observed_at']), datetime.fromisoformat(attempt['time'])
    assert 0 <= (attempted - observed).total_seconds() < 60
    assert datetime.fromisoformat(review['time']) < attempted
    assert attempted <= datetime.fromisoformat(LATEST_START)
    assert attempted + timedelta(seconds=wall) <= datetime.fromisoformat(FINISH)
    assert claim['finish_by'] == FINISH and attempt['notebook_sha256'] == review['notebook_sha256']
    access_path = dest / 'access-checker/access.json'; access = load(access_path)
    assert access['verdict'] == 'GO' and access['separate_checker'] and access['account'] == receipt['account']
    assert access['plan_checker_sha256'] == sha(plan_check_path(name))
    report = {'time': now().isoformat(), 'verdict': 'GO', 'separate_checker': True,
        'job': name, 'account': receipt['account'], 'submitted_at': claim['submitted_at'],
        'quota_hours': inv['gpu_hours_remaining'], 'required_physical_hours_with_reserve': reserved + physical + 1,
        'inventory_entries': len(inv['kernels']), 'private_group_shared': True,
        'access_checker_sha256': sha(access_path), 'source_commit': prepared['source_commit'],
        'evidence': {n: sha(launch / n) for n in ('plan.local.json', 'kernel/notebook.ipynb', 'inventory.json',
            'push-attempt.json', 'push-result.json', 'privacy.json', 'remote-metadata-v1.json')},
        'scope': 'Actual launch/admission/privacy only; no parity or image approval', 'producer_metrics_read': False}
    write(ROOT / 'outputs/handoff/v22/C' / f'v27C-{name}-launch-v281.json', report)
    print(json.dumps({'job': name, 'verdict': 'GO', 'quota': inv['gpu_hours_remaining']}))


if __name__ == '__main__':
    check(*sys.argv[1:])
