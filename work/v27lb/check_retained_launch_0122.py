"""Independently audit three exact new retained launches from raw receipts."""
import argparse
import json
from datetime import datetime, timedelta

import retained1080_operations
import retained_operations

CASES = {
    'c720-public': (retained_operations, 'public', 'acc16', 720),
    'c1080-public': (retained1080_operations, 'public', 'acc20', 1080),
    'c1080-a152': (retained1080_operations, 'a152', 'acc21', 1080),
}


def check(case):
    operations, panel, account, cursor = CASES[case]
    c = operations.collector
    job = operations.JOBS[panel]
    target = c.BUS / 'C' / f'v27C-{job}-launch-actual.json'
    assert not target.exists(), 'Preserve previous actual-launch evidence'
    with operations.configured():
        work, plan, _, claim = c.identity(job)
    pre = c.load(work / 'preflight.json')
    inventory = c.load(work / 'launch/inventory.json')
    submitted = c.load(work / 'launched.json')
    assert submitted['job'] == job and submitted['account'] == claim['account'] == account
    assert submitted['private_group_shared'] is True
    assert inventory['gpu_verified'] and inventory['kernels']
    assert inventory['gpu_batch_concurrent'] == 2
    assert inventory['inventory_gpu_jobs'] == [] and inventory['inventory_idle'] is True
    cap = 6.4 if panel == 'public' else 3.0
    assert pre['physical_gpu_hour_cap'] == claim['gpu_hours_estimate'] == cap
    assert inventory['gpu_hours_remaining'] >= cap + 1.0
    stamp = datetime.fromisoformat(inventory['observed_at'])
    assert stamp + timedelta(hours=cap) < datetime.fromisoformat(plan['finish_by'])
    assert plan['g1_checkpoint']['sources_seen'] == cursor
    assert plan['g1_checkpoint']['mode'] == 'retained'
    launcher = 'launch_retained_pair.py' if cursor == 720 else 'launch_retained1080_pair.py'
    assert c.sha(c.HERE / launcher) == pre['launcher_sha256']
    assert c.sha(c.HERE / 'launch_pilot_pair_r02.py') == pre['inherited_launcher_sha256']
    report = {'time': c.now().isoformat(), 'verdict': 'GO', 'job': job, 'account': account,
              'notebook_version': claim['notebook_version'], 'cursor': cursor,
              'inventory_entries': len(inventory['kernels']), 'quota_h': inventory['gpu_hours_remaining'],
              'reserved_physical_cap_h': cap, 'reserve_h': 1.0,
              'inventory_sha256': c.sha(work / 'launch/inventory.json'),
              'push_sha256': c.sha(work / 'launch/push-result.json'),
              'privacy_sha256': c.sha(work / 'launch/privacy.json'),
              'operational_preflight_sha256': c.sha(work / 'preflight.json'),
              'source_sha256': c.sha(__file__), 'GPU_model_result_GO': False,
              'scope': 'Actual first retained launch/private source/full admission only.'}
    c.atomic_json(target, report)
    print(json.dumps({'job': job, 'verdict': 'GO', 'GPU_model_result_GO': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', choices=CASES)
    check(parser.parse_args().case)
